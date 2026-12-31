import { japanese } from './ja'
import type { Language } from './types'

type Copy = Record<string, string>

const en: Copy = {
  title: 'Fleet Futures',
  subtitle: 'A live fleet transition game for shipping strategy workshops.',
  presenter: 'Presenter',
  participant: 'Participant',
  createSession: 'Create session',
  sessionTitle: 'Session title',
  joinCode: 'Join code',
  joinUrl: 'Join URL',
  participants: 'Participants',
  progress: 'Progress',
  openRound: 'Open round',
  lockRound: 'Lock round',
  runSimulation: 'Run simulation',
  publicRanking: 'Public ranking',
  hiddenRanking: 'Ranking hidden',
  leaderboard: 'Leaderboard',
  sharedCarbon: 'Shared carbon pressure',
  enterName: 'Enter username',
  join: 'Join',
  waiting: 'Waiting for presenter',
  submit: 'Submit strategy',
  update: 'Update strategy',
  submitted: 'Submitted. You can still update until the round is locked.',
  roundLocked: 'Round locked. Results are being prepared.',
  privateResults: 'The presenter has hidden the public ranking for now.',
  yourResult: 'Your result',
  portfolio: 'Portfolio allocation',
  total: 'Total',
  copyLink: 'Copy link',
  noResults: 'No results yet',
}

const ja: Copy = {
  title: 'Fleet Futures',
  subtitle: '海運戦略ワークショップのための船隊移行ゲーム。',
  presenter: '進行役画面',
  participant: '参加者',
  createSession: 'セッション作成',
  sessionTitle: 'セッション名',
  joinCode: '参加コード',
  joinUrl: '参加URL',
  participants: '参加者',
  progress: '進捗',
  openRound: 'ラウンド開始',
  lockRound: '締め切り',
  runSimulation: 'シミュレーション実行',
  publicRanking: 'ランキング公開',
  hiddenRanking: 'ランキング非公開',
  leaderboard: 'ランキング',
  sharedCarbon: '共有カーボン負荷',
  enterName: 'ユーザー名を入力',
  join: '参加',
  waiting: '進行役の開始を待っています',
  submit: '戦略を提出',
  update: '戦略を更新',
  submitted: '提出済みです。締め切りまでは更新できます。',
  roundLocked: '締め切りました。結果を準備中です。',
  privateResults: '進行役がランキングを非公開にしています。',
  yourResult: 'あなたの結果',
  portfolio: 'ポートフォリオ配分',
  total: '合計',
  copyLink: 'リンクをコピー',
  noResults: '結果はまだありません',
}

export function useCopy(language: Language) {
  const table = language === 'ja' ? ja : en
  return (key: keyof typeof en) => table[key] ?? en[key]
}

/** Translate display text only; API IDs and participant-entered text stay unchanged. */
export function translate(language: Language, text: string, values: Record<string, string | number> = {}) {
  const template = language === 'ja' ? japanese[text] ?? text : text
  return template.replace(/\{(\w+)\}/g, (match, key: string) =>
    Object.prototype.hasOwnProperty.call(values, key) ? String(values[key]) : match,
  )
}
