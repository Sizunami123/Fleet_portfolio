import { createContext, useContext } from 'react'
import type { Language } from './types'
import { translate } from './i18n'

export const LocaleContext = createContext<{
  language: Language
  setLanguage: (language: Language) => void
  tr: (text: string, values?: Record<string, string | number>) => string
}>({ language: 'en', setLanguage: () => {}, tr: (text, values) => translate('en', text, values) })

export function useLocale() {
  return useContext(LocaleContext)
}
