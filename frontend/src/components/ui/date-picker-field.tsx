import { format, parse } from 'date-fns'
import { es } from 'date-fns/locale'
import { CalendarIcon } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Calendar } from '@/components/ui/calendar'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { cn } from '@/lib/utils'

type DatePickerFieldProps = {
  value: string
  onChange: (value: string) => void
  placeholder: string
  className?: string
}

function parseDate(value: string): Date | undefined {
  if (!value) return undefined
  return parse(value, 'yyyy-MM-dd', new Date())
}

export function DatePickerField({ value, onChange, placeholder, className }: DatePickerFieldProps) {
  const selected = parseDate(value)

  return (
    <Popover>
      <PopoverTrigger render={<Button type="button" variant="outline" className={cn('mt-1 !h-10 w-full justify-start text-left font-normal', !selected && 'text-muted-foreground', className)} />}>
        <CalendarIcon className="mr-2 size-4" aria-hidden="true" />
        {selected ? format(selected, 'PPP', { locale: es }) : placeholder}
      </PopoverTrigger>
      <PopoverContent className="w-auto p-0" align="start">
        <Calendar
          mode="single"
          locale={es}
          selected={selected}
          defaultMonth={selected}
          onSelect={(date) => { if (date) onChange(format(date, 'yyyy-MM-dd')) }}
        />
      </PopoverContent>
    </Popover>
  )
}

type DateTimePickerFieldProps = {
  value: string
  onChange: (value: string) => void
  placeholder: string
  className?: string
}

const hourOptions = Array.from({ length: 24 }, (_, index) => String(index).padStart(2, '0'))
const minuteOptions = Array.from({ length: 60 }, (_, index) => String(index).padStart(2, '0'))

export function DateTimePickerField({ value, onChange, placeholder, className }: DateTimePickerFieldProps) {
  const dateValue = value.slice(0, 10)
  const timeValue = value.slice(11, 16)
  const selected = parseDate(dateValue)
  const hourValue = timeValue.slice(0, 2)
  const minuteValue = timeValue.slice(3, 5)

  const updateTime = (hour: string, minute: string) => {
    onChange(`${dateValue}T${hour}:${minute}`)
  }

  return (
    <Popover>
      <PopoverTrigger render={<Button type="button" variant="outline" className={cn('mt-1 !h-10 w-full justify-start text-left font-normal', !selected && 'text-muted-foreground', className)} />}>
        <CalendarIcon className="mr-2 size-4" aria-hidden="true" />
        {selected ? `${format(selected, 'dd/MM/yyyy', { locale: es })} · ${timeValue}` : placeholder}
      </PopoverTrigger>
      <PopoverContent className="w-auto p-0" align="start">
        <Calendar
          mode="single"
          locale={es}
          selected={selected}
          defaultMonth={selected}
          onSelect={(date) => { if (date) onChange(`${format(date, 'yyyy-MM-dd')}T${timeValue}`) }}
        />
        <div className="grid grid-cols-2 gap-3 border-t border-border p-3">
          <label className="text-sm font-medium">Hora<Select value={hourValue} onValueChange={(hour) => updateTime(hour ?? '00', minuteValue)}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue /></SelectTrigger><SelectContent>{hourOptions.map((hour) => <SelectItem key={hour} value={hour}>{hour}</SelectItem>)}</SelectContent></Select></label>
          <label className="text-sm font-medium">Minutos<Select value={minuteValue} onValueChange={(minute) => updateTime(hourValue, minute ?? '00')}><SelectTrigger className="mt-1 !h-10 w-full"><SelectValue /></SelectTrigger><SelectContent>{minuteOptions.map((minute) => <SelectItem key={minute} value={minute}>{minute}</SelectItem>)}</SelectContent></Select></label>
        </div>
      </PopoverContent>
    </Popover>
  )
}
