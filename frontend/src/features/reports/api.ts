import { apiRequest } from '@/lib/api-client'

export type ReportSummary = {
  from_date: string | null
  to_date: string | null
  language: string | null
  staff_id: number | null
  total_appointments: number
  scheduled_appointments: number
  cancelled_appointments: number
  total_consultations: number
  by_language: { language: string; consultations: number }[]
  by_staff: { staff_id: number; staff_name: string; consultations: number }[]
}

export type AuditEvent = {
  id: number
  actor_id: number | null
  action: string
  resource: string
  result: string
  occurred_at: string
}

export type AuditEventList = { items: AuditEvent[]; page: number; page_size: number; total: number }

export type SummaryFilters = { fromDate: string; toDate: string; language: string; staffId: string }

export async function getReportSummary(filters: SummaryFilters): Promise<ReportSummary> {
  const query = new URLSearchParams()
  if (filters.fromDate) query.set('from_date', filters.fromDate)
  if (filters.toDate) query.set('to_date', filters.toDate)
  if (filters.language) query.set('language', filters.language)
  if (filters.staffId) query.set('staff_id', filters.staffId)
  return apiRequest<ReportSummary>(`/reports/summary${query.size ? `?${query}` : ''}`)
}

export function getAuditEvents(page: number, pageSize = 25, viewKey = ''): Promise<AuditEventList> {
  const path = `/audit?page=${page}&page_size=${pageSize}`
  if (!viewKey) return apiRequest<AuditEventList>(path)
  return apiRequest<AuditEventList>(path, { headers: { 'X-Audit-View-Key': viewKey } })
}
