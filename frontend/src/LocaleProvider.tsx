import { useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { Globe2 } from 'lucide-react'
import type { Language } from './types'
import { translate } from './i18n'
import { LocaleContext, useLocale } from './localeContext'

const STORAGE_KEY = 'fleet-ui-language'

function initialLanguage(): Language {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'ja' || saved === 'en') return saved
  } catch { /* The language switch still works when browser storage is unavailable. */ }
  return navigator.language.toLowerCase().startsWith('ja') ? 'ja' : 'en'
}

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useState<Language>(initialLanguage)
  useEffect(() => {
    document.documentElement.lang = language
    document.title = language === 'ja' ? 'Fleet Futures | 船隊戦略ワークショップ' : 'Fleet Futures | Fleet Strategy Workshop'
    try { localStorage.setItem(STORAGE_KEY, language) } catch { /* Optional persistence. */ }
  }, [language])
  const value = useMemo(() => ({
    language,
    setLanguage,
    tr: (text: string, values?: Record<string, string | number>) => translate(language, text, values),
  }), [language])
  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>
}

export function LanguageSwitcher() {
  const { language, setLanguage, tr } = useLocale()
  return (
    <div className="language-switcher" role="group" aria-label={tr('Language')}>
      <Globe2 size={16} aria-hidden="true" />
      <button type="button" lang="en" aria-pressed={language === 'en'} onClick={() => setLanguage('en')}>English</button>
      <button type="button" lang="ja" aria-pressed={language === 'ja'} onClick={() => setLanguage('ja')}>日本語</button>
    </div>
  )
}
