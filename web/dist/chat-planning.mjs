import { dateKey, validatePlanItem } from './model.mjs';

// Prepara a alteração inteira antes de salvar, usando a agenda e o perfil atuais.
export function stageAssistantPlan(response, state, trips, today = dateKey(new Date())) {
  if (response.schedule_requested !== true || !response.itinerary.length) return null;
  const plan = [...state.plan], freeDates = [...new Set([...state.freeDates, ...response.itinerary.map(step => step.date)])].sort();
  let added = 0;
  for (const step of response.itinerary) {
    if (plan.some(item => item.code === step.codigo && item.date === step.date && item.period === step.period)) continue;
    const trip = trips.find(trip => trip.codigo === step.codigo);
    const error = validatePlanItem({ trip, date: step.date, period: step.period, plan, trips,
      profile: state.profile, freeDates, today });
    if (error) throw new Error(error);
    plan.push({ code: step.codigo, date: step.date, period: step.period });
    added++;
  }
  return { plan, freeDates, added };
}
