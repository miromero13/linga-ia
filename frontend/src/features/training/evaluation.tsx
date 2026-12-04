export type SplitMetrics = { chrf: number; exact_match: number; matched: number; total: number; examples: { id: string; source_text: string; expected: string; generated: string; chrf: number }[] }
export type TrainingEvaluation = {
  version: 2
  dataset: { received: number; cleaned: number; duplicates_removed: number; groups: number; train: number; validation: number; test: number }
  selected_epoch: number | null
  phase: string
  baseline: { validation?: SplitMetrics | null; test?: SplitMetrics | null }
  candidate: { validation?: SplitMetrics | null; test?: SplitMetrics | null }
  activation?: { accepted: boolean; reason: string } | null
}

const phaseLabels: Record<string, string> = {
  baseline_validation: 'Evaluando NLLB base en validación', training: 'Entrenando', validation: 'Comparando checkpoints en validación',
  saving: 'Guardando el mejor checkpoint', final_test: 'Evaluando prueba independiente', baseline_test: 'Comparando prueba contra NLLB base', completed: 'Evaluación terminada',
}
const score = (value?: SplitMetrics | null) => value ? value.chrf.toFixed(2) : 'Pendiente'

export function TrainingEvaluationPanel({ evaluation, activated }: { evaluation: TrainingEvaluation; activated?: boolean | null }) {
  const { dataset, baseline, candidate } = evaluation
  return <section className="space-y-4 rounded-lg border border-border p-4" aria-label="Evaluación automática">
    <div>
      <h3 className="font-semibold">Evaluación automática</h3>
      <p className="mt-1 text-sm text-muted-foreground">{phaseLabels[evaluation.phase] ?? evaluation.phase}</p>
    </div>
    <p>{dataset.received} filas recibidas · {dataset.cleaned} pares limpios · {dataset.duplicates_removed} duplicados eliminados</p>
    <p className="font-medium">{dataset.train} entrenamiento · {dataset.validation} validación · {dataset.test} prueba</p>
    <p className="text-sm text-muted-foreground">{dataset.groups} familias léxicas. Las frases casi idénticas se mantienen juntas; no es una validación lingüística ni una detección semántica perfecta.</p>
    {evaluation.selected_epoch != null && <p>Mejor época por validación: {evaluation.selected_epoch}</p>}
    <div className="overflow-x-auto"><table className="w-full text-left text-sm">
      <caption className="sr-only">Comparación contra NLLB base en datos separados</caption>
      <thead><tr><th className="p-2">Conjunto</th><th className="p-2">NLLB base chrF++</th><th className="p-2">Seleccionado chrF++</th><th className="p-2">Coincidencias exactas</th></tr></thead>
      <tbody>{(['validation', 'test'] as const).map((split) => <tr key={split} className="border-t border-border"><td className="p-2">{split === 'validation' ? 'Validación' : 'Prueba independiente'}</td><td className="p-2">{score(baseline[split])}</td><td className="p-2">{score(candidate[split])}</td><td className="p-2">{candidate[split] ? `${candidate[split]!.matched}/${candidate[split]!.total}` : 'Pendiente'}</td></tr>)}</tbody>
    </table></div>
    <p className="text-sm text-muted-foreground">chrF++ compara caracteres y palabras (0–100), no certifica corrección clínica. La validación elige la época; la prueba se reserva hasta después de elegirla. Ya no se exige memorizar todo el Excel.</p>
    {activated === true && <p role="status" className="font-medium">Modelo activado: mejoró la prueba frente a NLLB base sin retroceder en validación.</p>}
    {activated === false && <p role="status" className="font-medium">Modelo no activado: no superó la comparación independiente. Se conserva el modelo anterior.</p>}
    {!!candidate.test?.examples.length && <div className="space-y-2">
      <h4 className="font-medium">Frases de prueba que no se usaron para entrenar</h4>
      <p className="text-sm text-muted-foreground">Se muestran hasta cinco ejemplos, empezando por los de menor puntuación. Copialos al Probador solo si este trabajo quedó activado; de lo contrario, el Probador sigue usando el modelo anterior.</p>
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th className="p-2">Entrada en quechua</th><th className="p-2">Referencia del Excel</th><th className="p-2">Generada</th></tr></thead><tbody>{candidate.test.examples.map((row) => <tr key={row.id} className="border-t border-border"><td className="min-w-44 p-2">{row.source_text}</td><td className="min-w-44 p-2">{row.expected}</td><td className="min-w-44 p-2">{row.generated}</td></tr>)}</tbody></table></div>
    </div>}
  </section>
}
