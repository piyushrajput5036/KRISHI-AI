'use client';
import React, { useState } from 'react';
import { cn } from '@/lib/utils';

const API = (process.env.NEXT_PUBLIC_API_URL || '').replace(/\/$/, '');
const name = (s: string) => s.replace(/_/g, ' ').toUpperCase();

export function SoilPlan({ farmId }: { farmId: string }) {
  const [plan, setPlan] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [prices, setPrices] = useState<Record<string, string>>({});

  const generate = async () => {
    setBusy(true); setError('');
    try {
      const res = await fetch(`${API}/api/soil/plan/${farmId}`);
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail);
      setPlan(body);
    } catch (e: any) { setError(e.message || 'Could not generate the plan.'); }
    setBusy(false);
  };

  const items: any[] = plan ? [...plan.fertilizer.items, ...plan.cards.map((c: any) => c.quantity).filter(Boolean)] : [];
  const price = (i: any) => Number(prices[i.product] ?? i.price_per_kg ?? 0);
  const total = items.reduce((s, i) => s + i.total_kg * price(i), 0);
  const unpriced = items.some((i) => !price(i));

  return (
    <section className="bg-white p-4 sm:p-6 rounded-xl border border-gray-200 shadow-sm space-y-4">
      <h2 className="font-serif font-bold text-xl text-gray-800">Personalized Soil Improvement Action Plan</h2>
      <button onClick={generate} disabled={busy} className="bg-krishi-green text-white text-sm font-medium px-4 py-2 rounded-lg disabled:opacity-50">
        {busy ? 'Generating…' : plan ? 'Regenerate Plan' : 'Generate Soil Improvement Plan'}
      </button>
      {error && <p className="text-sm text-red-700">{error}</p>}
      {plan && (
        <div className="space-y-4 text-sm text-gray-700">
          {plan.season_note && <p className="p-3 rounded-lg bg-amber-50 text-amber-900">{plan.season_note}</p>}
          {plan.warnings.map((w: string) => <p key={w} className="p-3 rounded-lg bg-amber-50 text-amber-900">{w}</p>)}
          {!plan.cards.length && <p>No nutrient deficiencies among the measured values.</p>}
          {plan.cards.map((c: any) => (
            <details key={c.key} className={cn('rounded-lg border p-3', c.severity === 'Severe' ? 'border-red-300 bg-red-50' : 'border-amber-300 bg-amber-50')}>
              <summary className="cursor-pointer font-semibold">{c.name}: {c.value} {c.unit} · {c.severity} · {c.priority} priority</summary>
              <p className="mt-2">Target: {c.target} {c.unit}. {c.action}</p>
              <p>Organic option: {c.organic}. Method: {c.method}. Timing: {c.timing}. Risk if delayed: {c.impact}.</p>
            </details>
          ))}
          {!plan.fertilizer.available && <p>{plan.fertilizer.reason}</p>}
          {!!items.length && (
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead><tr className="text-xs text-gray-500">{['Input', 'When', 'kg/ha', 'kg/acre', 'Farm total (kg)', '₹/kg'].map((h) => <th key={h} className="p-2">{h}</th>)}</tr></thead>
                <tbody>{items.map((i, n) => (
                  <tr key={n} className="border-t">
                    <td className="p-2">{name(i.product)}</td><td className="p-2">{i.when}</td><td className="p-2">{i.kg_per_ha}</td><td className="p-2">{i.kg_per_acre}</td><td className="p-2">{i.total_kg}</td>
                    <td className="p-2"><input aria-label={`${name(i.product)} price per kg`} type="number" min="0" className="w-20 border rounded px-2 py-1" value={prices[i.product] ?? i.price_per_kg ?? ''} onChange={(e) => setPrices({ ...prices, [i.product]: e.target.value })} /></td>
                  </tr>
                ))}</tbody>
              </table>
              <p className="font-semibold mt-2">Estimated cost{unpriced ? ' (incomplete: enter missing prices)' : ''}: ₹{Math.round(total).toLocaleString('en-IN')}</p>
              <p className="text-xs text-gray-500">Urea and DAP are prefilled from government MRP (checked Dec 2026), not live market prices.</p>
            </div>
          )}
          <p>{plan.weather.note}{plan.weather.good_days.length ? ` Suitable days: ${plan.weather.good_days.join(', ')}.` : ''}</p>
          {plan.fertilizer.method && <p className="text-xs text-gray-500">{plan.fertilizer.method}</p>}
          {!!plan.missing.length && <p className="text-xs text-gray-500">Not measured: {plan.missing.join(', ')}.</p>}
        </div>
      )}
    </section>
  );
}
