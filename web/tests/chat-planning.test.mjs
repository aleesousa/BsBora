import test from 'node:test';
import assert from 'node:assert/strict';
import { stageAssistantPlan } from '../dist/chat-planning.mjs';
import { DEFAULT_PROFILE } from '../dist/model.mjs';

const day = '2026-11-14', today = '2026-11-10';
const trip = { codigo: 'P-01', preco_minimo: 0, preco_maximo: 0, adequado_criancas: true, regiao_administrativa: 'Plano Piloto' };
const step = { codigo: trip.codigo, date: day, period: 'tarde' };
const result = { schedule_requested: true, itinerary: [step] };
const state = () => ({ profile: { ...DEFAULT_PROFILE }, freeDates: [], plan: [], favorites: [] });

test('pedido explícito prepara roteiro e dia livre sem exigir marcação manual', () => {
  const current = state(), before = structuredClone(current);
  const staged = stageAssistantPlan(result, current, [trip], today);
  assert.deepEqual(staged.plan, [{ code: 'P-01', date: day, period: 'tarde' }]);
  assert.deepEqual(staged.freeDates, [day]);
  assert.equal(staged.added, 1);
  assert.deepEqual(current, before);
});

test('respostas informativas e sugestões não modificam a agenda', () => {
  for (const response of [{ ...result, schedule_requested: false }, { itinerary: [step] }, { ...result, itinerary: [] }]) {
    assert.equal(stageAssistantPlan(response, state(), [trip], today), null);
  }
});

test('valida saldo com transporte, conflitos, crianças e catálogo atual', () => {
  const original = state();
  assert.throws(() => stageAssistantPlan(result, original, [], today), /preço confirmado/);
  assert.throws(() => stageAssistantPlan(result, { ...original, profile: { ...original.profile, budget: 1000, reserve: 0 } }, [trip], today), /saldo/);
  assert.throws(() => stageAssistantPlan(result, { ...original, plan: [{ code: 'OUTRO', date: day, period: 'tarde' }] }, [trip], today), /já tem um passeio/);
  assert.throws(() => stageAssistantPlan(result, { ...original, profile: { ...original.profile, children: true } }, [{ ...trip, adequado_criancas: null }], today), /infantil/);
  assert.deepEqual(original.plan, []);
  assert.deepEqual(original.freeDates, []);
});

test('falha em outra etapa não aplica um roteiro parcial nem libera dias', () => {
  const current = state(), before = structuredClone(current);
  current.profile.budget = 3000; current.profile.reserve = 0;
  const response = { ...result, itinerary: [step, { ...step, codigo: 'P-02', period: 'noite' }] };
  assert.throws(() => stageAssistantPlan(response, current, [trip, { ...trip, codigo: 'P-02' }], today), /saldo/);
  assert.deepEqual(current.plan, before.plan);
  assert.deepEqual(current.freeDates, before.freeDates);
});

test('não duplica etapas já salvas e respeita o horário fixo do cinema', () => {
  const current = state(); current.plan = [{ code: trip.codigo, date: day, period: 'tarde' }]; current.freeDates = [day];
  assert.equal(stageAssistantPlan(result, current, [trip], today).added, 0);
  assert.equal(stageAssistantPlan(result, current, [trip], today).plan.length, 1);
  assert.throws(() => stageAssistantPlan(result, state(), [{ ...trip, sessao_data: day, sessao_periodo: 'noite' }], today), /horário fixos/);
});

test('datas inválidas e passadas não são adicionadas', () => {
  for (const date of ['2026-02-31', '2026-11-09']) {
    assert.throws(() => stageAssistantPlan({ ...result, itinerary: [{ ...step, date }] }, state(), [trip], today), /data de hoje/);
  }
});
