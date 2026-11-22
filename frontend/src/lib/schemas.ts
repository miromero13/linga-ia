import { z } from 'zod'

export const sourceLanguageSchema = z.enum(['ayr', 'quy'])
export type SourceLanguage = z.infer<typeof sourceLanguageSchema>
