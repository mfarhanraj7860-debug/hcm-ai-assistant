export interface ChatHistoryMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface ChatQuestion {
  question: string
  history?: ChatHistoryMessage[]
}

export interface ChatSource {
  policy_name: string
  version: number
  page_number: number | null
  policy_id?: string
  section?: string
}

export interface ChatAnswer {
  answer: string
  sources: ChatSource[]
  status?: string
}
