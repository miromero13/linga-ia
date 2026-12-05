import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { DateTimePickerField } from '@/components/ui/date-picker-field'
import { apiRequest } from '@/lib/api-client'
import { TranslatorButton } from '@/features/translator/translator-button'

type Vital = {
  id: number
  patient_id: number
  recorded_at: string
  temperature_c: number
  heart_rate_bpm: number
  respiratory_rate: number
  systolic_bp: number
  diastolic_bp: number
  oxygen_saturation: number
  notes: string | null
}

type VitalSignDialogProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  patientId: number
  patientName: string
  appointmentId?: number
  onSaved?: () => void
}

const createEmptyForm = () => ({
  recorded_at: new Date().toISOString().slice(0, 16),
  temperature_c: '',
  heart_rate_bpm: '',
  respiratory_rate: '',
  systolic_bp: '',
  diastolic_bp: '',
  oxygen_saturation: '',
  notes: '',
})

const inputClass = 'mt-1 h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground shadow-xs outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50'

export function VitalSignDialog({ open, onOpenChange, patientId, patientName, appointmentId, onSaved }: VitalSignDialogProps) {
  const [form, setForm] = useState(createEmptyForm)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (open) {
      setForm(createEmptyForm())
      setError(null)
    }
  }, [open, patientId])

  const set = (key: keyof ReturnType<typeof createEmptyForm>) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setForm((current) => ({ ...current, [key]: event.target.value }))
  }

  async function record(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    const systolic = Number(form.systolic_bp)
    const diastolic = Number(form.diastolic_bp)
    if (systolic <= diastolic) {
      setError('La presión diastólica debe ser menor que la sistólica.')
      return
    }

    const payload = {
      ...form,
      ...(appointmentId ? { appointment_id: appointmentId } : {}),
      recorded_at: new Date(form.recorded_at).toISOString(),
      temperature_c: Number(form.temperature_c),
      heart_rate_bpm: Number(form.heart_rate_bpm),
      respiratory_rate: Number(form.respiratory_rate),
      systolic_bp: systolic,
      diastolic_bp: diastolic,
      oxygen_saturation: Number(form.oxygen_saturation),
      notes: form.notes || null,
    }

    try {
      await apiRequest<Vital>(`/patients/${patientId}/vitals`, {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      onSaved?.()
      onOpenChange(false)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudieron registrar los signos vitales.')
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Agregar signos vitales</DialogTitle>
          <DialogDescription>{patientName}. Puede haber varias mediciones en la misma fecha.</DialogDescription>
        </DialogHeader>
        {appointmentId && <TranslatorButton patientId={patientId} appointmentId={appointmentId} workflow="vitals" formActive={open} />}
        {error && <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={record}>
          <label className="block sm:col-span-2">Fecha y hora de la medición<DateTimePickerField value={form.recorded_at} onChange={(value) => setForm((current) => ({ ...current, recorded_at: value }))} placeholder="Seleccioná fecha y hora" /></label>
          <label>Temperatura (°C)<input className={inputClass} type="number" min="25" max="45" step="0.1" required value={form.temperature_c} onChange={set('temperature_c')} /></label>
          <label>Frecuencia cardíaca (lpm)<input className={inputClass} type="number" min="20" max="250" required value={form.heart_rate_bpm} onChange={set('heart_rate_bpm')} /></label>
          <label>Frecuencia respiratoria (/min)<input className={inputClass} type="number" min="5" max="80" required value={form.respiratory_rate} onChange={set('respiratory_rate')} /></label>
          <label>Presión sistólica<input className={inputClass} type="number" min="40" max="300" required value={form.systolic_bp} onChange={set('systolic_bp')} /></label>
          <label>Presión diastólica<input className={inputClass} type="number" min="20" max="200" required value={form.diastolic_bp} onChange={set('diastolic_bp')} /></label>
          <label>Saturación de oxígeno (%)<input className={inputClass} type="number" min="0" max="100" step="0.1" required value={form.oxygen_saturation} onChange={set('oxygen_saturation')} /></label>
          <label>Notas<textarea className={`${inputClass} min-h-24`} maxLength={1000} value={form.notes} onChange={set('notes')} /></label>
          <div className="flex justify-end gap-2 sm:col-span-2"><Button type="button" variant="outline" onClick={() => onOpenChange(false)}>Cancelar</Button><Button type="submit">Guardar signos vitales</Button></div>
        </form>
      </DialogContent>
    </Dialog>
  )
}
