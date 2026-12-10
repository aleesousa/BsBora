import test from 'node:test';
import assert from 'node:assert/strict';
import { centavosFromInput, createPlannerSession, PlannerError, plannerEndpoint, requestPlanner, validFinancial } from '../dist/financial-planner.mjs';
import { normalizeState, stageFinancialPlan, summarize } from '../dist/model.mjs';
import { renderFinancialCosts, renderPlannerResults } from '../dist/financial-planner-view.mjs';

const cost = { descricao: 'Transporte ida e volta', categoria: 'transporte', valor_centavos: 2200,
  incidencia: 'grupo', quantidade: 1, subtotal_centavos: 2200, tipo_valor: 'estimado', fonte: 'Estimativa de rota', observacao: null };
const approved = { status: 'aprovado', total_conhecido_centavos: 2200, total_centavos: 2200,
  saldo_restante_centavos: 2800, excedente_orcamento_centavos: 0, dados_faltantes: [], custos_discriminados: [cost] };
const incomplete = { ...approved, status: 'dados_insuficientes', total_centavos: null,
  saldo_restante_centavos: null, excedente_orcamento_centavos: null, dados_faltantes: ['custos[1].valor_centavos'],
  custos_discriminados: [cost, { ...cost, descricao: 'Almoço', categoria: 'alimentacao', valor_centavos: null, subtotal_centavos: null }] };
const suggestion = { opcao: 1, codigo: 'parque', nome: 'Parque', motivo: 'Combina com o pedido',
  status_financeiro: 'aprovado', custos: approved, custo_total_centavos: 2200 };
const plan = { session_id: 'sessao', sugestoes: [suggestion], avisos: [], agentes: [], llm: 'ollama',
  avaliacoes_financeiras: [{ execution_id: 'execucao', codigo: 'parque', versao_proposta: 'versao',
    proposta: { custos: [cost] }, resultado: approved }] };
const detail = { session_id: 'sessao', opcao: 1, passeio: suggestion, custos: approved,
  etapas: [{ horario: '09:00', atividade: 'Saída', observacao: null }], avisos: [],
  plano_b_chuva: { codigo: null, descricao: 'Sem alternativa coberta com aprovação financeira.' } };

test('converte entrada decimal em centavos sem aceitar valores inválidos ou arredondar frações', () => {
  for (const [input, cents] of [['20', 2000], ['0', 0], ['0.01', 1], ['12,34', 1234], ['1.1', 110]]) {
    assert.equal(centavosFromInput(input), cents);
  }
  for (const input of ['', '-1', '1.001', 'true', 'NaN', 'Infinity', '9007199254740991']) {
    assert.throws(() => centavosFromInput(input));
  }
});

test('recusa aprovações com custos desconhecidos, pendências, excesso ou perda de precisão', () => {
  assert.equal(validFinancial(approved), true);
  assert.equal(validFinancial(incomplete), true);
  for (const invalid of [{ ...approved, total_centavos: null }, { ...approved, saldo_restante_centavos: -1 },
    { ...approved, dados_faltantes: ['custos'] }, { ...approved, custos_discriminados: incomplete.custos_discriminados },
    { ...approved, total_centavos: 2 ** 53 }, { ...approved, total_centavos: '2200' }]) {
    assert.equal(validFinancial(invalid), false);
  }
});

test('resolve a API local em 4173 e preserva endpoints configurados', () => {
  assert.equal(plannerEndpoint('/api/agents/planner', 'planejar', { protocol: 'http:', port: '4173', hostname: 'localhost' }),
    'http://localhost:8000/api/agents/planner/planejar');
  assert.equal(plannerEndpoint('https://api.example.org/planner/', 'detalhar'), 'https://api.example.org/planner/detalhar');
});

test('envia somente o contrato do planejamento e preserva custos parciais', async () => {
  const body = { participantes: 2, orcamento_centavos: 5000 };
  const result = await requestPlanner('/api/agents/planner', 'planejar', body, { fetcher: async (url, options) => {
    assert.equal(url, '/api/agents/planner/planejar');
    assert.deepEqual(JSON.parse(options.body), body);
    assert.equal(options.headers['Content-Type'], 'application/json');
    assert.ok(options.signal);
    return Response.json({ ...plan, sugestoes: [], avaliacoes_financeiras: [{ ...plan.avaliacoes_financeiras[0], resultado: incomplete }] });
  } });
  assert.equal(result.avaliacoes_financeiras[0].resultado.total_centavos, null);
  assert.equal(result.avaliacoes_financeiras[0].resultado.total_conhecido_centavos, 2200);
});

test('preserva o erro HTTP sem transformar sessão expirada ou reprovação em sucesso', async () => {
  for (const status of [404, 409]) {
    await assert.rejects(requestPlanner('/api/agents/planner', 'detalhar', {}, {
      fetcher: async () => Response.json({ detail: 'Peça novas sugestões.' }, { status }),
    }), error => error.status === status && error.message === 'Peça novas sugestões.');
  }
});

test('seleciona com o session_id recebido e recusa opções sem aprovação', async () => {
  const requests = [];
  const session = createPlannerSession({ request: async (endpoint, phase, body) => {
    requests.push({ phase, body }); return phase === 'planejar' ? plan : detail;
  } });
  await session.plan({ mensagem: 'Passeio' });
  await session.detail(2);
  assert.equal(requests.length, 1);
  await session.detail(1);
  assert.deepEqual(requests[1], { phase: 'detalhar', body: { session_id: 'sessao', opcao: 1 } });
  assert.equal(session.state.detail.custos.status, 'aprovado');
});

test('a interface rejeita sugestões reprovadas ou com total inconsistente', async () => {
  for (const invalid of [{ ...suggestion, status_financeiro: 'revisao_necessaria' },
    { ...suggestion, custo_total_centavos: 1 }, { ...suggestion, custos: incomplete }]) {
    const session = createPlannerSession({ request: async () => ({ ...plan, sugestoes: [invalid] }) });
    await session.plan({});
    assert.equal(session.state.plan, null);
    assert.match(session.state.error, /inconsistentes/);
  }
});

test('publica custos antes das justificativas e atualiza somente os motivos da execução atual', async () => {
  let resolve, signal;
  const updates = [];
  const inicial = { ...plan, execution_id: 'execucao', justificativas_pendentes: true };
  const session = createPlannerSession({ onJustifications: options => updates.push(options),
    request: async (_, phase, body, options) => {
      if (phase === 'planejar') {
        assert.equal(options.respostaRapida, true);
        return inicial;
      }
      assert.equal(phase, 'justificar');
      assert.deepEqual(body, { session_id: 'sessao', execution_id: 'execucao' });
      signal = options.signal;
      return new Promise(done => { resolve = done; });
    } });
  await session.plan({});
  assert.equal(session.state.pending, null);
  assert.equal(session.state.plan.sugestoes[0].motivo, suggestion.motivo);
  resolve({ execution_id: 'execucao', motivos: { parque: 'Trilha no parque', inventado: 'Outro passeio' } });
  await new Promise(done => setImmediate(done));
  assert.deepEqual(updates, [[{ ...suggestion, motivo: 'Trilha no parque' }]]);
  assert.equal(session.state.plan.sugestoes[0].custos, approved);

  await session.plan({});
  session.invalidate();
  assert.equal(signal.aborted, true);
  resolve({ execution_id: 'execucao', motivos: { parque: 'Resultado antigo' } });
  await new Promise(done => setImmediate(done));
  assert.equal(updates.length, 1);
  assert.equal(session.state.plan, null);
});

test('alterar o pedido ou cancelar impede resposta antiga, mesmo com fetch que ignora cancelamento', async () => {
  for (const invalidate of [session => session.invalidate(), session => session.cancel()]) {
    let resolve, signal;
    const session = createPlannerSession({ request: (endpoint, phase, body, options) => {
      signal = options.signal; return new Promise(done => { resolve = done; });
    } });
    const pending = session.plan({});
    invalidate(session); resolve(plan); await pending;
    assert.equal(signal.aborted, true);
    assert.equal(session.state.plan, null);
    assert.equal(session.state.error, null);
  }
});

test('resposta de detalhamento antigo não aparece após mudar o pedido', async () => {
  let resolve;
  const session = createPlannerSession({ request: async (endpoint, phase) => phase === 'planejar' ? plan
    : new Promise(done => { resolve = done; }) });
  await session.plan({});
  const pending = session.detail(1);
  session.invalidate(); resolve(detail); await pending;
  assert.equal(session.state.detail, null);
  assert.equal(session.state.plan, null);
});

test('sessão expirada ou custo alterado pede nova consulta e remove opções antigas', async () => {
  for (const status of [404, 409]) {
    const session = createPlannerSession({ request: async (endpoint, phase) => {
      if (phase === 'planejar') return plan;
      throw new PlannerError('A opção deixou de ter aprovação financeira.', status);
    } });
    await session.plan({}); await session.detail(1);
    assert.equal(session.state.plan, null);
    assert.equal(session.state.detail, null);
    assert.match(session.state.error, /novas opções/);
  }
});

test('recusa plano B reprovado e roteiro com outro código', async () => {
  for (const invalid of [{ ...detail, passeio: { ...suggestion, codigo: 'outro' } },
    { ...detail, plano_b_chuva: { codigo: 'caro', descricao: 'Coberto', custos: { ...approved, status: 'revisao_necessaria' } } }]) {
    const session = createPlannerSession({ request: async (endpoint, phase) => phase === 'planejar' ? plan : invalid });
    await session.plan({}); await session.detail(1);
    assert.equal(session.state.detail, null);
    assert.match(session.state.error, /inconsistentes/);
  }
});

const requestBody = { data: '2027-02-03', participantes: 4, meio_transporte: 'moto' };
const confirmed = { ...detail, data: requestBody.data, participantes: 4, passeio: {
  ...suggestion, regiao_administrativa: 'Guará', sessao_horario: '18:30:00',
} };

test('opção única entra no mês com o total reavaliado e sobrevive à recarga sem catálogo', async () => {
  const now = new Date('2027-01-02T12:00:00');
  const state = normalizeState(null, [], now);
  const updatedCosts = { ...approved, total_centavos: 0, total_conhecido_centavos: 0,
    custos_discriminados: [], saldo_restante_centavos: 5000 };
  const session = createPlannerSession({
    request: async (_, phase) => phase === 'planejar' ? plan : { ...confirmed, custos: updatedCosts },
    onApproved: item => Object.assign(state, stageFinancialPlan(item, state, [], '2027-01-02')),
  });
  await session.plan(requestBody);
  await session.plan(requestBody);
  assert.equal(session.state.error, null);
  assert.equal(state.plan.length, 1);
  const [item] = state.plan;
  assert.deepEqual([item.code, item.date, item.period, item.financial.total, item.financial.participants, item.financial.transport],
    ['parque', requestBody.data, 'noite', 0, 4, 'moto']);
  assert.ok(state.freeDates.includes(item.date));
  assert.deepEqual(normalizeState(JSON.parse(JSON.stringify(state)), [], now), state);
});

test('várias alternativas aguardam a escolha e somente a escolhida afeta o saldo do mês', async () => {
  const second = { ...confirmed.passeio, opcao: 2, codigo: 'outro', sessao_horario: null };
  const state = normalizeState(null, [], new Date('2027-01-02T12:00:00'));
  const session = createPlannerSession({
    request: async (_, phase) => phase === 'planejar' ? { ...plan, sugestoes: [suggestion, second] }
      : { ...confirmed, opcao: 2, passeio: second, etapas: [] },
    onApproved: item => Object.assign(state, stageFinancialPlan(item, state, [], '2027-01-02')),
  });
  await session.plan(requestBody);
  assert.deepEqual(state.plan, []);
  await session.detail(2);
  assert.equal(session.state.error, null);
  assert.deepEqual(state.plan.map(({ code, period }) => [code, period]), [['outro', 'a_confirmar']]);
  assert.equal(summarize(state.plan, [], state.profile, '2027-02').total, 2200);
  assert.equal(summarize(state.plan, [], state.profile, '2027-01').total, 0);
});

test('revalidação recusada, conflito ou falta de saldo mantém a agenda anterior', async () => {
  for (const reason of ['reprovado', 'conflito', 'saldo']) {
    const state = normalizeState(null, [], new Date('2027-01-02T12:00:00'));
    if (reason === 'conflito') state.plan.push({ code: 'ocupado', date: requestBody.data, period: 'noite' });
    if (reason === 'saldo') state.profile.budget = state.profile.reserve;
    const before = structuredClone(state);
    const session = createPlannerSession({
      request: async (_, phase) => {
        if (phase === 'planejar') return plan;
        if (reason === 'reprovado') throw new PlannerError('A opção deixou de ter aprovação financeira.', 409);
        return confirmed;
      },
      onApproved: item => Object.assign(state, stageFinancialPlan(item, state, [], '2027-01-02')),
    });
    await session.plan(requestBody);
    assert.ok(session.state.error);
    assert.deepEqual(state, before);
  }
});

// DOM mínimo, como nos testes de referências do catálogo, sem novas dependências.
function container() {
  const doc = { createElement: tag => ({ tag, textContent: '', children: [], ownerDocument: doc, dataset: {}, style: {}, attributes: {},
    setAttribute(name, value) { this.attributes[name] = value; },
    append(...nodes) { this.children.push(...nodes); }, replaceChildren(...nodes) { this.children = nodes; } }) };
  return doc.createElement('div');
}
const descendants = node => [node, ...node.children.flatMap(descendants)];
const textOf = node => descendants(node).map(n => n.textContent).join('\n');

test('mostra subtotal conhecido, pendências, incidência e estimativa sem total definitivo', () => {
  const root = container(); renderFinancialCosts(root, incomplete);
  const text = textOf(root);
  assert.match(text, /Subtotal conhecido do grupo/);
  assert.match(text, /R\$.*22,00/);
  assert.match(text, /Estimativa/);
  assert.match(text, /Uma cobrança para o grupo/);
  assert.match(text, /Almoço: informe o valor/);
  assert.doesNotMatch(text, /Total previsto do grupo|null|undefined/);
});

test('exibe a fonte do ingresso como link nos cartões de avaliação financeira', () => {
  const root = container();
  const eventUrl = 'https://example.org/evento?data=2026-12-03';
  const otherUrl = 'https://example.org/outro-evento';
  const entry = { ...cost, descricao: 'Ingresso', categoria: 'entradas', fonte: eventUrl };
  const costs = { ...approved, custos_discriminados: [entry, cost] };
  const otherEntry = { ...entry, fonte: otherUrl };
  const other = { codigo: 'outro', proposta: { custos: [otherEntry] }, resultado: {
    ...incomplete, custos_discriminados: [otherEntry, { ...cost, fonte: 'javascript:alert(1)' },
      { ...cost, fonte: null }],
  } };
  renderPlannerResults(root, { plan: { ...plan,
    sugestoes: [{ ...suggestion, fonte_url: eventUrl, custos: costs }],
    avaliacoes_financeiras: [...plan.avaliacoes_financeiras, other],
  } });

  const links = descendants(root).filter(node => node.tag === 'a');
  assert.deepEqual(links.map(link => [link.textContent, link.href, link.target, link.rel]), [
    ['Consultar fonte do passeio', eventUrl, '_blank', 'noopener noreferrer'],
    [eventUrl, eventUrl, '_blank', 'noopener noreferrer'],
    [otherUrl, otherUrl, '_blank', 'noopener noreferrer'],
  ]);
  assert.match(textOf(root), /Fonte: Estimativa de rota/);
});

test('usa texto seguro e não cria botão de confirmação para propostas incompletas', () => {
  const root = container();
  renderPlannerResults(root, { plan: { ...plan, sugestoes: [], agentes: [{ fonte: 'mock' }],
    avaliacoes_financeiras: [{ ...plan.avaliacoes_financeiras[0], resultado: { ...incomplete,
      custos_discriminados: [{ ...cost, descricao: '<script>alert(1)</script>' }, incomplete.custos_discriminados[1]] } }] } });
  assert.equal(descendants(root).some(n => n.tag === 'button' || n.tag === 'script'), false);
  assert.ok(textOf(root).includes('<script>alert(1)</script>'));
  assert.match(textOf(root), /simuladas/);
});

test('exibe o motivo quando não há horário para o passeio', () => {
  const root = container();
  const warning = 'Não foi possível confirmar um horário para o passeio.';
  renderPlannerResults(root, { plan, detail: { ...detail, etapas: [], avisos: [warning] } });
  assert.equal(root.children[0].textContent, 'Horário do passeio a confirmar');
  assert.equal(descendants(root).some(n => n.className === 'financial-timeline'), false);
  const warnings = descendants(root).find(n => n.className === 'financial-warnings');
  assert.equal(warnings.open, true);
  assert.ok(textOf(warnings).includes(warning));
  assert.ok(root.children.indexOf(warnings) < root.children.findIndex(n => n.textContent === detail.passeio.nome));
});

test('exibe o conflito de agenda diretamente quando a busca fica sem opções', () => {
  const root = container();
  const warning = 'A tarde de 12/12/2026 já está ocupada em Meu mês. Escolha outro período ou outra data.';
  renderPlannerResults(root, { plan: { ...plan, sugestoes: [], avaliacoes_financeiras: [], avisos: [warning] } });
  const warnings = descendants(root).find(n => n.className === 'financial-warnings');
  assert.equal(warnings.open, true);
  assert.ok(textOf(warnings).includes(warning));
});

test('destaca os avisos antes das avaliações quando só há opções com pendências', () => {
  const root = container();
  const warning = 'Informe o valor do almoço para confirmar a opção.';
  renderPlannerResults(root, { plan: { ...plan, sugestoes: [], avisos: [warning],
    avaliacoes_financeiras: [{ ...plan.avaliacoes_financeiras[0], resultado: incomplete }],
  } });

  const warnings = root.children.find(n => n.className === 'financial-warnings');
  assert.equal(warnings.open, true);
  assert.ok(textOf(warnings).includes(warning));
  assert.equal(root.children[0].attributes['aria-describedby'], warnings.children[1].id);
  assert.ok(root.children.indexOf(warnings) < root.children.findIndex(n => n.className === 'financial-evaluations'));
});

test('exibe os avisos antes das opções aprovadas e os abre se um agente falhou', () => {
  const root = container();
  for (const situacao of ['ok', 'timeout']) {
    renderPlannerResults(root, { plan: { ...plan, agentes: [{ situacao }], avisos: ['O custo inclui uma estimativa.'] } });
    const warnings = root.children.find(n => n.className === 'financial-warnings');
    assert.equal(warnings.open, situacao === 'timeout');
    assert.ok(root.children.indexOf(warnings) < root.children.findIndex(n => n.className === 'financial-options'));
  }
});

test('rodapé mostra as medições da resposta atual e preserva tempos iguais a zero', () => {
  const root = container();
  const timedPlan = { ...plan, observability: { request_id: 'planejamento', total_elapsed_ms: 3510,
    planejador_elapsed_ms: 1200, eventos_elapsed_ms: 1.25, financeiro_elapsed_ms: 0 } };
  renderPlannerResults(root, { plan: timedPlan });
  const rows = () => root.children.at(-1).children.map(row => row.children.map(node => node.textContent));
  assert.deepEqual(rows(), [
    ['Resposta total:', '3,51 s'], ['Resposta do A-Planejador:', '1,20 s'],
    ['Resposta do A-Eventos:', '1,25 ms'], ['Resposta do A-Financeiro:', '0 ms'],
  ]);

  renderPlannerResults(root, { plan: timedPlan, detail: { ...detail, observability: {
    request_id: 'detalhamento', total_elapsed_ms: 870, planejador_elapsed_ms: 700,
    eventos_elapsed_ms: null, financeiro_elapsed_ms: 22,
  } } });
  assert.equal(root.children.at(-1).dataset.requestId, 'detalhamento');
  assert.deepEqual(rows(), [
    ['Resposta total:', '870 ms'], ['Resposta do A-Planejador:', '700 ms'],
    ['Resposta do A-Eventos:', 'Não acionado'], ['Resposta do A-Financeiro:', '22 ms'],
  ]);
});

test('envia o formulário como JSON na mesma rota, com e sem os bytes do cartaz', async t => {
  const body = { mensagem: 'Só posso sair depois das 18h e tenho R$ 50', orcamento_centavos: 5000 };
  const cartaz = new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], 'cartaz.png', { type: 'image/png' });
  class TestFileReader {
    async readAsDataURL(file) {
      this.result = `data:${file.type};base64,${Buffer.from(await file.arrayBuffer()).toString('base64')}`;
      this.onload();
    }
  }
  const fileReader = globalThis.FileReader;
  globalThis.FileReader = TestFileReader;
  t.after(() => { globalThis.FileReader = fileReader; });
  await requestPlanner('/api/agents/planner', 'planejar', body, { cartaz, fetcher: async (url, options) => {
    assert.equal(url, '/api/agents/planner/planejar');
    assert.equal(options.headers['Content-Type'], 'application/json');
    assert.deepEqual(JSON.parse(options.body), { ...body, imagem_cartaz_base64: 'iVBORw==' });
    return Response.json(plan);
  } });
  await requestPlanner('/api/agents/planner', 'planejar', body, { cartaz: null, fetcher: async (url, options) => {
    assert.equal(url, '/api/agents/planner/planejar');
    assert.deepEqual(JSON.parse(options.body), body);
    return Response.json(plan);
  } });

  const chamadas = [];
  const session = createPlannerSession({ request: async (endpoint, phase, corpo, options) => {
    chamadas.push(options.cartaz ?? null); return plan;
  } });
  await session.plan(body, { cartaz });
  await session.plan(body);
  assert.deepEqual(chamadas, [cartaz, null]);
});

test('aceita R$ 50, R$ 35 e preço cortado nos dois contratos e só inclui a opção aprovada em Meu mês', async () => {
  const entry = { ...cost, categoria: 'entradas', descricao: 'Ingresso', incidencia: 'por_pessoa',
    valor_centavos: 3000, subtotal_centavos: 3000, tipo_valor: 'confirmado' };
  const bus = { ...cost, valor_centavos: 1200, subtotal_centavos: 1200 };
  const unreadable = { ...entry, valor_centavos: null, subtotal_centavos: null };
  const costs50 = { ...approved, total_centavos: 4200, total_conhecido_centavos: 4200,
    saldo_restante_centavos: 800, custos_discriminados: [entry, bus] };
  const costs35 = { ...costs50, status: 'revisao_necessaria', saldo_restante_centavos: -700,
    excedente_orcamento_centavos: 700 };
  const costsCut = { ...incomplete, total_conhecido_centavos: 1200, dados_faltantes: ['custos[0].valor_centavos'],
    custos_discriminados: [unreadable, bus] };
  const priceWarning = 'Confirme o preço do ingresso ou envie uma imagem mais legível.';

  for (const multipart of [false, true]) {
    for (const [budget, costs, cut] of [[5000, costs50, false], [3500, costs35, false], [5000, costsCut, true]]) {
      const option = { ...confirmed.passeio, sessao_horario: '19:00:00', status_financeiro: costs.status,
        custo_total_centavos: costs.total_centavos, custos: costs };
      const response = { ...plan, sugestoes: cut && !multipart ? [] : [option], avaliacoes_financeiras: [],
        avisos: cut ? [priceWarning] : [], ...(multipart
          ? { cartaz: {}, analise_cartaz: { pendencias: cut ? [priceWarning] : [] } }
          : { extracao_cartaz: { status: cut ? 'incompleta' : 'completa' }, conciliacao_cartaz: {} }) };
      const monthly = normalizeState(null, [], new Date('2027-01-02T12:00:00'));
      const requests = [];
      const session = createPlannerSession({ request: async (_, phase) => {
        requests.push(phase);
        return phase === 'planejar' ? response : { ...confirmed, passeio: option, custos: costs };
      }, onApproved: item => Object.assign(monthly, stageFinancialPlan(item, monthly, [], '2027-01-02')) });

      await session.plan({ ...requestBody, orcamento_centavos: budget });
      assert.equal(session.state.error, null);
      assert.equal(session.state.plan, response);
      if (costs.status === 'aprovado') {
        assert.deepEqual(requests, ['planejar', 'detalhar']);
        assert.equal(monthly.plan[0].financial.total, 4200);
      } else {
        await session.detail(1);
        assert.deepEqual(requests, ['planejar']);
        assert.deepEqual(monthly.plan, []);
      }

      const root = container();
      renderPlannerResults(root, { plan: session.state.plan });
      assert.equal(descendants(root).some(node => node.dataset.financialOption === 1), costs.status === 'aprovado');
      if (cut) assert.ok(textOf(root).includes(priceWarning));
      else assert.match(textOf(root), /R\$.*42,00/);
    }
  }
});

test('mantém os custos e avisos visíveis sem agendar cartaz com divergência', async () => {
  const aviso = 'Cartaz anuncia 20:00 e catálogo indica 19:00.';
  const response = { ...plan, conciliacao_cartaz: {
    status: 'divergencia', precisa_confirmacao: true, divergencias: [{ mensagem: aviso }],
  } };
  const phases = [];
  const session = createPlannerSession({
    request: async (_, phase) => { phases.push(phase); return response; },
    onApproved: () => assert.fail('Cartaz divergente entrou em Meu mês'),
  });

  await session.plan(requestBody);
  await session.detail(1);
  assert.deepEqual(phases, ['planejar']);
  assert.equal(session.state.error, null);
  const root = container();
  renderPlannerResults(root, session.state);
  assert.ok(textOf(root).includes(aviso));
  assert.ok(textOf(root).includes('Aprovado financeiramente'));
  assert.ok(textOf(root).includes('cartaz atualizado'));
  assert.ok(descendants(root).every(node => node.dataset.financialOption == null));
});

test('só inclui um evento ausente do catálogo depois da escolha explícita', async () => {
  const response = { ...plan, conciliacao_cartaz: { status: 'ausente', precisa_confirmacao: true },
    avisos: ['Avaliação preliminar com dados do cartaz.'] };
  const phases = [], items = [];
  const session = createPlannerSession({
    request: async (_, phase) => { phases.push(phase); return phase === 'planejar' ? response : confirmed; },
    onApproved: item => items.push(item),
  });

  await session.plan(requestBody);
  assert.deepEqual(phases, ['planejar']);
  assert.deepEqual(items, []);
  const root = container();
  renderPlannerResults(root, session.state);
  assert.ok(textOf(root).includes('Avaliação preliminar com dados do cartaz.'));
  assert.ok(textOf(root).includes('Usar dados do cartaz e adicionar a Meu mês'));

  await session.detail(1);
  assert.deepEqual(phases, ['planejar', 'detalhar']);
  assert.equal(items.length, 1);
});
