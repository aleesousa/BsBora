import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DEFAULT_PROFILE, estimateTrip, summarize, validatePlanItem, normalizeState } from '../dist/model.mjs';

const trips = JSON.parse(readFileSync(new URL('../dist/catalogo-demo.json', import.meta.url), 'utf8'));
const profile = { ...DEFAULT_PROFILE, interests: ['natureza'] };
const [free, paid, , , , unknown] = trips;
const context = { trip:free, date:'2026-11-07', period:'tarde', plan:[], trips, profile, freeDates:['2026-11-07','2026-12-05'], today:'2026-11-03' };

test('preço desconhecido impede estimativa e inclusão, sem virar gratuidade', () => {
  assert.equal(estimateTrip(unknown, profile), null);
  assert.match(validatePlanItem({ ...context, trip:unknown }), /preço confirmado/);
});
test('entrada gratuita ainda inclui ida e volta de todas as pessoas', () => {
  assert.deepEqual(estimateTrip(free, profile), { entry:0, transport:2000, total:2000, distance:6 });
});
test('RF54 - Programa Vai de Graça: transporte por ônibus é gratuito aos domingos e feriados no DF', () => {
  // 2026-11-08 é domingo
  assert.deepEqual(estimateTrip(free, profile, '2026-11-08'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2026-11-15 é domingo e feriado (Proclamação da República)
  assert.deepEqual(estimateTrip(free, profile, '2026-11-15'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2026-11-30 é feriado distrital do DF (Dia do Evangélico)
  assert.deepEqual(estimateTrip(free, profile, '2026-11-30'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2026-04-03 é Sexta-feira Santa / Paixão de Cristo (feriado móvel)
  assert.deepEqual(estimateTrip(free, profile, '2026-04-03'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2026-06-04 é Corpus Christi (feriado móvel)
  assert.deepEqual(estimateTrip(free, profile, '2026-06-04'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2026-11-07 é sábado (dia tarifado normalmente: 2 pessoas * R$ 5 ida e volta = R$ 20,00)
  assert.deepEqual(estimateTrip(free, profile, '2026-11-07'), { entry: 0, transport: 2000, total: 2000, distance: 6 });

  // Feriados de 2027
  // 2027-01-01 é sexta-feira (Ano Novo / Confraternização Universal)
  assert.deepEqual(estimateTrip(free, profile, '2027-01-01'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2027-03-26 é Sexta-feira Santa / Paixão de Cristo de 2027
  assert.deepEqual(estimateTrip(free, profile, '2027-03-26'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2027-04-21 é quarta-feira (Tiradentes / Aniversário de Brasília)
  assert.deepEqual(estimateTrip(free, profile, '2027-04-21'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2027-05-27 é Corpus Christi de 2027
  assert.deepEqual(estimateTrip(free, profile, '2027-05-27'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2027-11-30 é terça-feira (Dia do Evangélico DF)
  assert.deepEqual(estimateTrip(free, profile, '2027-11-30'), { entry: 0, transport: 0, total: 0, distance: 6 });
  // 2027-03-25 é quinta-feira comum (tarifado normal)
  assert.deepEqual(estimateTrip(free, profile, '2027-03-25'), { entry: 0, transport: 2000, total: 2000, distance: 6 });
});
test('orçamento usa o maior preço da faixa de entrada', () => {
  const cost = estimateTrip(paid, profile);
  assert.equal(cost.entry, 4000);
  assert.equal(cost.total, 6000);
});
test('carro e aplicativo consideram veículos adicionais para mais de quatro pessoas', () => {
  for (const transport of ['carro','aplicativo']) {
    const single = estimateTrip(free, { ...profile, transport, participants:4 });
    const double = estimateTrip(free, { ...profile, transport, participants:5 });
    assert.equal(double.transport, single.transport * 2);
    assert.ok(Number.isInteger(double.total));
  }
});
test('soma desconta a reserva e os custos em centavos', () => {
  assert.deepEqual(summarize([{code:free.codigo,date:'2026-11-07',period:'tarde'},{code:paid.codigo,date:'2026-11-14',period:'tarde'}], trips, profile, '2026-11'), {total:8000,reserve:3000,available:24000});
});
test('reserva bloqueia gasto que caberia apenas no orçamento bruto', () => {
  assert.match(validatePlanItem({...context,profile:{...profile,budget:4000,reserve:3000}}),/ultrapassa/);
  assert.equal(validatePlanItem({...context,profile:{...profile,budget:5000,reserve:3000}}), null);
});
test('não permite datas passadas, inválidas ou não livres', () => {
  assert.match(validatePlanItem({...context,date:'2026-11-02'}),/hoje/);
  assert.match(validatePlanItem({...context,date:'2026-11-31',freeDates:['2026-11-31']}),/hoje/);
  assert.match(validatePlanItem({...context,date:'2026-11-08'}),/dia como livre/);
});
test('impede conflito de período e permite outro turno do mesmo dia', () => {
  const plan=[{code:paid.codigo,date:'2026-11-07',period:'tarde'}];
  assert.match(validatePlanItem({...context,plan}),/já tem um passeio/);
  assert.equal(validatePlanItem({...context,plan,period:'manha'}),null);
});
test('limite de orçamento é mensal, sem misturar gastos de meses diferentes', () => {
  const p={...profile,budget:5000,reserve:3000};
  const plan=[{code:free.codigo,date:'2026-11-07',period:'tarde'}];
  assert.equal(validatePlanItem({...context,plan,profile:p,date:'2026-12-05'}),null);
  assert.deepEqual(summarize(plan,trips,p,'2026-12'),{total:0,reserve:3000,available:2000});
});
test('estado persistido inválido é corrigido e entradas conflitantes são descartadas', () => {
  const raw={profile:{participants:-3,budget:-1,reserve:500000,transport:'aviao',name:'x'.repeat(100)},freeDates:['2026-11-07','2026-11-07','2026-11-31','2020-01-01'],favorites:['WEB-001','WEB-001','inexistente'],plan:[{code:'WEB-001',date:'2026-11-07',period:'tarde'},{code:'WEB-002',date:'2026-11-07',period:'tarde'},{code:'WEB-006',date:'2026-11-07',period:'manha'}]};
  const state=normalizeState(raw,trips,new Date('2026-11-03T12:00:00'));
  assert.equal(state.profile.participants,2);
  assert.equal(state.profile.reserve,state.profile.budget);
  assert.equal(state.profile.name.length,40);
  assert.deepEqual(state.freeDates,['2026-11-07']);
  assert.deepEqual(state.favorites,['WEB-001']);
  assert.equal(state.plan.length,0);
});
test('restauração preserva planos viáveis em meses diferentes', () => {
  const raw={profile:{...profile,budget:5000,reserve:3000},freeDates:['2026-11-07','2026-12-05'],plan:[{code:free.codigo,date:'2026-11-07',period:'tarde'},{code:free.codigo,date:'2026-12-05',period:'tarde'}]};
  assert.equal(normalizeState(raw,trips,new Date('2026-11-03T12:00:00')).plan.length,2);
});
