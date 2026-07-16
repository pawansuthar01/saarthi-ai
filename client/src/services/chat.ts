import { api } from '@/lib/api';

export interface ChatSession {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
}

export type AIBlock =
  | { type: 'text'; content: string }
  | { type: 'list'; title?: string; items: string[] }
  | { type: 'table'; title?: string; columns: string[]; rows: string[][] }
  | {
      type: 'cards';
      title?: string;
      cards: Array<{
        title: string;
        description?: string;
        source?: string;
        cta?: string;
        prompt?: string;
        actions?: Array<{ label: string; prompt: string }>;
        meta?: Record<string, string>;
      }>;
    }
  | { type: 'questions'; title?: string; description?: string; questions: Array<{ question: string; options?: string[]; placeholder?: string }> }
  | { type: 'steps'; title?: string; steps: string[] }
  | { type: 'summary'; title?: string; fields: Array<{ label: string; value: string }> };

export interface Message {
  id: string;
  chatId: string;
  sender: 'user' | 'assistant';
  content: string;
  createdAt: string;
  blocks?: AIBlock[];
}

const MOCK_CHATS: ChatSession[] = [
  { id: 'chat_1', title: 'AI Welfare Navigator Plan', createdAt: '2026-07-10T10:00:00Z', updatedAt: '2026-07-10T10:30:00Z' },
  { id: 'chat_2', title: 'Student Benefits Research', createdAt: '2026-07-12T14:22:00Z', updatedAt: '2026-07-12T15:00:00Z' },
  { id: 'chat_3', title: 'Scholarship Eligibility Idea', createdAt: '2026-07-14T09:15:00Z', updatedAt: '2026-07-14T09:40:00Z' },
  { id: 'chat_4', title: 'Saved HR Resume Screener', createdAt: '2026-07-14T10:10:00Z', updatedAt: '2026-07-14T10:22:00Z' },
  { id: 'chat_5', title: 'Finance Invoice Quick Win', createdAt: '2026-07-14T11:05:00Z', updatedAt: '2026-07-14T11:28:00Z' },
  { id: 'chat_6', title: 'Operations Workflow Plan', createdAt: '2026-07-14T12:20:00Z', updatedAt: '2026-07-14T12:43:00Z' },
  { id: 'chat_7', title: 'Customer Churn Research', createdAt: '2026-07-14T13:40:00Z', updatedAt: '2026-07-14T14:05:00Z' },
  { id: 'chat_8', title: 'Team AI Roadmap Plan', createdAt: '2026-07-14T14:30:00Z', updatedAt: '2026-07-14T14:52:00Z' },
  { id: 'chat_9', title: 'Document OCR Saved Idea', createdAt: '2026-07-14T15:15:00Z', updatedAt: '2026-07-14T15:39:00Z' },
  { id: 'chat_10', title: 'Real Estate Assistant Plan', createdAt: '2026-07-14T16:00:00Z', updatedAt: '2026-07-14T16:24:00Z' },
  { id: 'chat_11', title: 'Clinic Appointment Bot Idea', createdAt: '2026-07-14T16:45:00Z', updatedAt: '2026-07-14T17:02:00Z' },
  { id: 'chat_12', title: 'Legal Review Research', createdAt: '2026-07-14T17:30:00Z', updatedAt: '2026-07-14T17:56:00Z' },
  { id: 'chat_13', title: 'Retail Forecasting Plan', createdAt: '2026-07-15T08:10:00Z', updatedAt: '2026-07-15T08:33:00Z' },
  { id: 'chat_14', title: 'Education Quiz Quick Win', createdAt: '2026-07-15T09:00:00Z', updatedAt: '2026-07-15T09:18:00Z' },
  { id: 'chat_15', title: 'Manufacturing Vision Research', createdAt: '2026-07-15T09:45:00Z', updatedAt: '2026-07-15T10:07:00Z' },
  { id: 'chat_16', title: 'Founder Briefing Saved Plan', createdAt: '2026-07-15T10:30:00Z', updatedAt: '2026-07-15T10:49:00Z' },
  { id: 'chat_17', title: 'Data Analytics Copilot Idea', createdAt: '2026-07-15T11:15:00Z', updatedAt: '2026-07-15T11:37:00Z' },
  { id: 'chat_18', title: 'Recruiter Outreach Plan', createdAt: '2026-07-15T12:00:00Z', updatedAt: '2026-07-15T12:21:00Z' }
];

const MOCK_MESSAGES: Record<string, Message[]> = {
  chat_1: [
    { id: 'msg_1_1', chatId: 'chat_1', sender: 'user', content: 'Main Rajasthan ka BCA student hu, father farmer hain, income 1.8 lakh. Mere liye kaun se benefits ho sakte hain?', createdAt: '2026-07-10T10:00:00Z' },
    {
      id: 'msg_1_2',
      chatId: 'chat_1',
      sender: 'assistant',
      content: 'I found a few high-priority benefit matches. This is an initial eligibility map, not final approval.',
      createdAt: '2026-07-10T10:02:00Z',
      blocks: [
        {
          type: 'summary',
          title: 'Profile understood',
          fields: [
            { label: 'State', value: 'Rajasthan' },
            { label: 'Education', value: 'BCA student' },
            { label: 'Family income', value: '1.8 lakh/year' },
            { label: 'Parent occupation', value: 'Farmer' }
          ]
        },
        {
          type: 'cards',
          title: 'Recommended benefits',
          cards: [
            {
              title: 'Post-matric scholarship',
              description: 'Strong education benefit match for a college student from a lower-income family.',
              source: 'State scholarship portal / college scholarship desk',
              cta: 'Check eligibility',
              prompt: 'Check eligibility for Post-matric scholarship using my profile.',
              actions: [
                { label: 'View official portal', prompt: 'Show the official portal and documents for Post-matric scholarship.' },
                { label: 'Start application', prompt: 'Create a step-by-step application plan for Post-matric scholarship.' }
              ],
              meta: { Match: '92%', Priority: 'High' }
            },
            {
              title: 'Student skill program',
              description: 'Useful for BCA career readiness, internships, and job-linked training.',
              source: 'Skill India / state skill mission',
              cta: 'View required details',
              prompt: 'Show required details for Student skill program.',
              actions: [
                { label: 'More details', prompt: 'Give me more details about the Student skill program match.' }
              ],
              meta: { Match: '84%', Priority: 'Medium' }
            },
            {
              title: 'Farmer family subsidy check',
              description: 'Father occupation can unlock agriculture-linked benefits or insurance checks.',
              source: 'Agriculture department benefit registry',
              cta: 'Find documents',
              prompt: 'Find required documents for farmer family subsidy benefits.',
              meta: { Match: '78%', Priority: 'Medium' }
            }
          ]
        },
        {
          type: 'table',
          title: 'Document readiness',
          columns: ['Document', 'Needed for', 'Status'],
          rows: [
            ['Income certificate', 'Scholarship and subsidies', 'Missing'],
            ['College ID', 'Student benefits', 'Required'],
            ['Domicile certificate', 'State benefits', 'Check'],
            ['Bank account', 'Direct benefit transfer', 'Required']
          ]
        },
        {
          type: 'steps',
          title: 'Next actions',
          steps: [
            'Collect income certificate and domicile proof.',
            'Confirm category and college enrollment details.',
            'Apply first for high-match scholarship benefits.',
            'Then check farmer-family insurance and subsidy programs.'
          ]
        }
      ]
    }
  ],
  chat_2: [
    { id: 'msg_2_1', chatId: 'chat_2', sender: 'user', content: 'Student ke liye scholarship, insurance aur skill program ko kaise prioritize kare?', createdAt: '2026-07-12T14:22:00Z' },
    {
      id: 'msg_2_2',
      chatId: 'chat_2',
      sender: 'assistant',
      content: 'Prioritize benefits by urgency, eligibility confidence, and required documents.',
      createdAt: '2026-07-12T14:24:00Z',
      blocks: [
        {
          type: 'list',
          title: 'Priority logic',
          items: [
            'High deadline + high eligibility comes first.',
            'Benefits with missing documents move into document collection.',
            'Low-effort applications should be submitted early.'
          ]
        },
        {
          type: 'table',
          title: 'Benefit priority',
          columns: ['Benefit type', 'Why it matters', 'Priority'],
          rows: [
            ['Scholarship', 'Direct education cost support', 'High'],
            ['Insurance', 'Family risk protection', 'Medium'],
            ['Skill program', 'Improves job opportunity', 'Medium']
          ]
        }
      ]
    }
  ],
  chat_3: [
    { id: 'msg_3_1', chatId: 'chat_3', sender: 'user', content: 'How do we score leads effectively using AI?', createdAt: '2026-07-14T09:15:00Z' },
    { id: 'msg_3_2', chatId: 'chat_3', sender: 'assistant', content: 'Strategic Initiative: AI lead scoring can rank prospects using CRM activity, call notes, and buyer intent. Fit score: 81/100. Impact is high, difficulty is medium, and the next step is defining scoring signals.', createdAt: '2026-07-14T09:17:00Z' }
  ],
  chat_4: [
    { id: 'msg_4_1', chatId: 'chat_4', sender: 'user', content: 'Can AI help shortlist resumes faster?', createdAt: '2026-07-14T10:10:00Z' },
    { id: 'msg_4_2', chatId: 'chat_4', sender: 'assistant', content: 'Saved Opportunity: Resume screening can rank candidates against role criteria, flag missing skills, and draft interview questions. Fit score: 79/100. Impact is medium-high, difficulty is medium, and guardrails are important.', createdAt: '2026-07-14T10:12:00Z' }
  ],
  chat_5: [
    { id: 'msg_5_1', chatId: 'chat_5', sender: 'user', content: 'What finance tasks are good for automation?', createdAt: '2026-07-14T11:05:00Z' },
    { id: 'msg_5_2', chatId: 'chat_5', sender: 'assistant', content: 'Quick Win: Invoice extraction can read vendor, amount, due date, and line items from PDFs. Fit score: 86/100. Impact is high, difficulty is low, and the first version can ship in 1-2 weeks.', createdAt: '2026-07-14T11:08:00Z' }
  ],
  chat_6: [
    { id: 'msg_6_1', chatId: 'chat_6', sender: 'user', content: 'How do I find workflow bottlenecks?', createdAt: '2026-07-14T12:20:00Z' },
    { id: 'msg_6_2', chatId: 'chat_6', sender: 'assistant', content: 'Plan: Map repetitive handoffs, manual data entry, and approval delays. Fit score: 80/100. Impact is medium-high, difficulty is low, and the best next step is a workflow audit.', createdAt: '2026-07-14T12:24:00Z' }
  ],
  chat_7: [
    { id: 'msg_7_1', chatId: 'chat_7', sender: 'user', content: 'Can we predict which customers may churn?', createdAt: '2026-07-14T13:40:00Z' },
    { id: 'msg_7_2', chatId: 'chat_7', sender: 'assistant', content: 'Research Opportunity: A churn model can combine usage, support tickets, renewal dates, and sentiment signals. Fit score: 77/100. Impact is high, difficulty is medium, and data readiness should be checked first.', createdAt: '2026-07-14T13:43:00Z' }
  ],
  chat_8: [
    { id: 'msg_8_1', chatId: 'chat_8', sender: 'user', content: 'What should my team learn first about AI?', createdAt: '2026-07-14T14:30:00Z' },
    { id: 'msg_8_2', chatId: 'chat_8', sender: 'assistant', content: 'Plan: A 30-day AI training roadmap should cover prompt patterns, workflow selection, data privacy, and ROI tracking. Fit score: 82/100. Impact is medium-high, difficulty is low.', createdAt: '2026-07-14T14:33:00Z' }
  ],
  chat_9: [
    { id: 'msg_9_1', chatId: 'chat_9', sender: 'user', content: 'We have many scanned documents. What AI project fits?', createdAt: '2026-07-14T15:15:00Z' },
    { id: 'msg_9_2', chatId: 'chat_9', sender: 'assistant', content: 'Saved Opportunity: OCR and document classification can extract fields, route documents, and reduce manual review. Fit score: 83/100. Impact is high, difficulty is medium, and a pilot can start with 50 sample files.', createdAt: '2026-07-14T15:18:00Z' }
  ],
  chat_10: [
    { id: 'msg_10_1', chatId: 'chat_10', sender: 'user', content: 'How can a real estate team use AI for leads?', createdAt: '2026-07-14T16:00:00Z' },
    { id: 'msg_10_2', chatId: 'chat_10', sender: 'assistant', content: 'Plan: A real estate assistant can qualify leads, summarize property preferences, schedule followups, and generate listing suggestions. Fit score: 81/100. Impact is high, difficulty is medium.', createdAt: '2026-07-14T16:03:00Z' }
  ],
  chat_11: [
    { id: 'msg_11_1', chatId: 'chat_11', sender: 'user', content: 'Can clinics automate appointments?', createdAt: '2026-07-14T16:45:00Z' },
    { id: 'msg_11_2', chatId: 'chat_11', sender: 'assistant', content: 'Idea: A clinic scheduling bot can handle appointment requests, reminders, cancellations, and basic intake while escalating clinical questions. Fit score: 78/100. Impact is medium-high, difficulty is medium.', createdAt: '2026-07-14T16:48:00Z' }
  ],
  chat_12: [
    { id: 'msg_12_1', chatId: 'chat_12', sender: 'user', content: 'Is contract review a good AI use case?', createdAt: '2026-07-14T17:30:00Z' },
    { id: 'msg_12_2', chatId: 'chat_12', sender: 'assistant', content: 'Research Opportunity: Contract review can flag risky clauses, compare against templates, and produce summaries. Fit score: 76/100. Impact is high, difficulty is medium-high, and human approval is required.', createdAt: '2026-07-14T17:33:00Z' }
  ],
  chat_13: [
    { id: 'msg_13_1', chatId: 'chat_13', sender: 'user', content: 'How can retail use forecasting?', createdAt: '2026-07-15T08:10:00Z' },
    { id: 'msg_13_2', chatId: 'chat_13', sender: 'assistant', content: 'Plan: Demand forecasting can improve inventory planning by combining sales history, promotions, seasonality, and local events. Fit score: 80/100. Impact is high, difficulty is medium.', createdAt: '2026-07-15T08:13:00Z' }
  ],
  chat_14: [
    { id: 'msg_14_1', chatId: 'chat_14', sender: 'user', content: 'Can AI generate quizzes from lessons?', createdAt: '2026-07-15T09:00:00Z' },
    { id: 'msg_14_2', chatId: 'chat_14', sender: 'assistant', content: 'Quick Win: Lesson-to-quiz generation can create questions by grade level, objective, difficulty, and answer explanations. Fit score: 87/100. Impact is medium-high, difficulty is low.', createdAt: '2026-07-15T09:03:00Z' }
  ],
  chat_15: [
    { id: 'msg_15_1', chatId: 'chat_15', sender: 'user', content: 'What about AI for factory defects?', createdAt: '2026-07-15T09:45:00Z' },
    { id: 'msg_15_2', chatId: 'chat_15', sender: 'assistant', content: 'Research Opportunity: Computer vision can inspect product images, flag defects, and route uncertain cases to reviewers. Fit score: 74/100. Impact is high, difficulty is medium-high.', createdAt: '2026-07-15T09:48:00Z' }
  ],
  chat_16: [
    { id: 'msg_16_1', chatId: 'chat_16', sender: 'user', content: 'I need a daily briefing assistant.', createdAt: '2026-07-15T10:30:00Z' },
    { id: 'msg_16_2', chatId: 'chat_16', sender: 'assistant', content: 'Saved Plan: A daily briefing bot can summarize KPIs, customer escalations, calendar risks, and priority decisions. Fit score: 85/100. Impact is high, difficulty is low-medium.', createdAt: '2026-07-15T10:33:00Z' }
  ],
  chat_17: [
    { id: 'msg_17_1', chatId: 'chat_17', sender: 'user', content: 'Can non-technical teams use analytics AI?', createdAt: '2026-07-15T11:15:00Z' },
    { id: 'msg_17_2', chatId: 'chat_17', sender: 'assistant', content: 'Idea: A data analytics copilot can translate plain-language questions into dashboards, SQL, and trend summaries. Fit score: 82/100. Impact is high, difficulty is medium.', createdAt: '2026-07-15T11:18:00Z' }
  ],
  chat_18: [
    { id: 'msg_18_1', chatId: 'chat_18', sender: 'user', content: 'How can recruiters personalize outreach?', createdAt: '2026-07-15T12:00:00Z' },
    { id: 'msg_18_2', chatId: 'chat_18', sender: 'assistant', content: 'Plan: Recruiter outreach AI can draft messages using candidate background, role fit, location, and hiring urgency. Fit score: 79/100. Impact is medium-high, difficulty is low-medium.', createdAt: '2026-07-15T12:03:00Z' }
  ]
};

const CHAT_STORAGE_KEY = 'ai-opportunity-copilot:chats';
const MESSAGE_STORAGE_KEY = 'ai-opportunity-copilot:messages';

function canUseStorage() {
  return typeof window !== 'undefined' && Boolean(window.localStorage);
}

function readStoredChats(): ChatSession[] {
  if (!canUseStorage()) return [...MOCK_CHATS];

  const stored = localStorage.getItem(CHAT_STORAGE_KEY);
  if (!stored) {
    localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(MOCK_CHATS));
    return [...MOCK_CHATS];
  }

  try {
    const parsed = JSON.parse(stored);
    if (!Array.isArray(parsed)) return [...MOCK_CHATS];
    const mockIds = new Set(MOCK_CHATS.map(chat => chat.id));
    const customChats = parsed.filter((chat: ChatSession) => chat?.id && !mockIds.has(chat.id));
    return [...MOCK_CHATS, ...customChats];
  } catch {
    return [...MOCK_CHATS];
  }
}

function writeStoredChats(chats: ChatSession[]) {
  if (canUseStorage()) {
    localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(chats));
  }
}

function readStoredMessages(): Record<string, Message[]> {
  if (!canUseStorage()) return { ...MOCK_MESSAGES };

  const stored = localStorage.getItem(MESSAGE_STORAGE_KEY);
  if (!stored) {
    localStorage.setItem(MESSAGE_STORAGE_KEY, JSON.stringify(MOCK_MESSAGES));
    return { ...MOCK_MESSAGES };
  }

  try {
    const parsed = JSON.parse(stored);
    if (!parsed || typeof parsed !== 'object') return { ...MOCK_MESSAGES };
    return { ...parsed, ...MOCK_MESSAGES };
  } catch {
    return { ...MOCK_MESSAGES };
  }
}

function writeStoredMessages(messages: Record<string, Message[]>) {
  if (canUseStorage()) {
    localStorage.setItem(MESSAGE_STORAGE_KEY, JSON.stringify(messages));
  }
}

function touchChat(chatId: string, title?: string) {
  const chats = readStoredChats();
  const nextChats = chats.map(chat =>
    chat.id === chatId
      ? { ...chat, title: title || chat.title, updatedAt: new Date().toISOString() }
      : chat
  );
  writeStoredChats(nextChats);
  return nextChats;
}

function buildMockAssistantResponse(query: string): { content: string; blocks?: AIBlock[] } {
  const normalized = query.toLowerCase();
  const words = normalized.split(/\s+/).filter(Boolean);
  const asksForRecommendation = ['find', 'recommend', 'suggest', 'search', 'match'].some(term => normalized.includes(term));
  const hasUsefulContext = words.length > 7 || ['skill', 'experience', 'location', 'remote', 'salary', 'bca', 'developer', 'design', 'income', 'rajasthan', 'farmer', 'student'].some(term => normalized.includes(term));
  const asksForJob = normalized.includes('job') || normalized.includes('career') || normalized.includes('internship');

  if (asksForRecommendation && !hasUsefulContext) {
    const target = asksForJob ? 'job matches' : 'recommendations';
    return {
      content: `I can find better ${target}, but I need a little context first. Fill these answers and I will narrow the result.`,
      blocks: [
        {
          type: 'questions',
          title: 'A few questions',
          description: 'Good recommendations need the goal, user profile, constraints, and priority.',
          questions: [
            {
              question: 'What exactly should I find?',
              options: asksForJob ? ['Internship', 'Fresher job', 'Remote role', 'Part-time work'] : ['Benefits', 'Jobs', 'Courses', 'Tools'],
              placeholder: asksForJob ? 'Example: React internship, fresher job, remote AI role' : 'Example: benefits, courses, jobs, tools'
            },
            {
              question: 'Who is this for?',
              options: ['Student', 'Fresher', 'Working professional', 'Family member'],
              placeholder: 'Example: BCA student, farmer family, fresher developer'
            },
            {
              question: 'Any location, budget, deadline, or eligibility limits?',
              options: asksForJob ? ['Remote', 'Jaipur', 'Delhi NCR', 'Any India'] : ['Rajasthan', 'This week', 'Low budget', 'Official only'],
              placeholder: 'Example: Rajasthan, remote, income 1.8 lakh, apply this week'
            },
            {
              question: 'What should I optimize for?',
              options: asksForJob ? ['Fast hiring', 'Remote', 'Better salary', 'Beginner friendly'] : ['Highest match', 'Fastest action', 'Official source', 'Lowest effort']
            }
          ]
        }
      ]
    };
  }

  if (asksForJob && hasUsefulContext) {
    return {
      content: 'I found a few job-style matches based on the context. These are ranked by fit and next action.',
      blocks: [
        {
          type: 'cards',
          title: 'Best matches',
          cards: [
            {
              title: 'Frontend Developer Intern',
              description: 'Good fit if the user has React, JavaScript, and UI project experience.',
              source: 'Job board / company careers page',
              cta: 'Apply now',
              prompt: 'Create an application plan for Frontend Developer Intern.',
              actions: [
                { label: 'More details', prompt: 'Give me more details about Frontend Developer Intern requirements.' },
                { label: 'Prepare resume', prompt: 'Tailor my resume for Frontend Developer Intern.' }
              ],
              meta: { Match: '86%', Priority: 'High' }
            },
            {
              title: 'AI Operations Assistant',
              description: 'Useful if the user knows prompt workflows, spreadsheets, and basic automation.',
              source: 'Startup hiring pages',
              cta: 'View details',
              prompt: 'Show more details for AI Operations Assistant.',
              actions: [
                { label: 'Skill gaps', prompt: 'Find my skill gaps for AI Operations Assistant.' }
              ],
              meta: { Match: '78%', Priority: 'Medium' }
            }
          ]
        },
        {
          type: 'questions',
          title: 'Refine results',
          questions: [
            { question: 'Should I optimize for salary, remote work, or fast hiring?', options: ['Salary', 'Remote', 'Fast hiring'] }
          ]
        }
      ]
    };
  }

  if (
    normalized.includes('scheme') ||
    normalized.includes('scholarship') ||
    normalized.includes('rajasthan') ||
    normalized.includes('farmer') ||
    normalized.includes('income') ||
    normalized.includes('student')
  ) {
    return {
      content: 'I mapped the user profile into possible benefit matches. Use this as a recommendation view first, then verify final rules from official sources.',
      blocks: [
        {
          type: 'summary',
          title: 'Profile signals',
          fields: [
            { label: 'Location', value: normalized.includes('rajasthan') ? 'Rajasthan' : 'Not specified' },
            { label: 'Education', value: normalized.includes('bca') ? 'BCA student' : 'Student / learner' },
            { label: 'Income', value: normalized.includes('1.8') ? '1.8 lakh/year' : 'Needs confirmation' },
            { label: 'Family context', value: normalized.includes('farmer') ? 'Farmer family' : 'Needs confirmation' }
          ]
        },
        {
          type: 'cards',
          title: 'Best matches',
          cards: [
            {
              title: 'Education scholarship',
              description: 'Likely first priority because education, income, and state context are strong eligibility signals.',
              source: 'Scholarship portal / institution verification',
              cta: 'Check eligibility',
              prompt: 'Check eligibility for Education scholarship.',
              actions: [
                { label: 'View official portal', prompt: 'Show official portal and documents for Education scholarship.' },
                { label: 'Start application', prompt: 'Create application steps for Education scholarship.' }
              ],
              meta: { Match: '90%', Priority: 'High' }
            },
            {
              title: 'Skill development program',
              description: 'Useful for career growth and job-linked training after BCA.',
              source: 'Skill development mission',
              cta: 'Compare programs',
              prompt: 'Compare matching skill development programs.',
              actions: [
                { label: 'More details', prompt: 'Give me more details about the Skill development program.' }
              ],
              meta: { Match: '82%', Priority: 'Medium' }
            },
            {
              title: 'Family support benefits',
              description: 'Farmer-family details can unlock subsidy, insurance, or pension checks.',
              source: 'Welfare and agriculture departments',
              cta: 'Find missing data',
              prompt: 'Find missing data for Family support benefits.',
              meta: { Match: '76%', Priority: 'Medium' }
            }
          ]
        },
        {
          type: 'table',
          title: 'Missing information',
          columns: ['Field', 'Why needed', 'Status'],
          rows: [
            ['Category', 'Scholarship eligibility rules', 'Ask user'],
            ['College type', 'State/private/central benefit matching', 'Ask user'],
            ['Income certificate', 'Proof for income-based benefits', 'Likely needed'],
            ['Bank details', 'Direct benefit transfer', 'Required later']
          ]
        },
        {
          type: 'steps',
          title: 'Recommended flow',
          steps: [
            'Confirm category, college type, and exact annual income.',
            'Shortlist high-confidence scholarship and education benefits.',
            'Collect missing documents before form deadlines.',
            'Then check insurance, subsidy, and skill-program matches.'
          ]
        }
      ]
    };
  }

  if (normalized.includes('compare') || normalized.includes('priority') || normalized.includes('roadmap')) {
    return {
      content: 'Here is a structured plan view. The same renderer can support benefits, jobs, AI opportunities, or any future recommendation type.',
      blocks: [
        {
          type: 'table',
          title: 'Priority comparison',
          columns: ['Option', 'Impact', 'Effort', 'Next step'],
          rows: [
            ['High-confidence match', 'High', 'Low', 'Collect required documents'],
            ['Medium-confidence match', 'Medium', 'Medium', 'Ask missing profile questions'],
            ['Long-term opportunity', 'High', 'High', 'Create action roadmap']
          ]
        },
        {
          type: 'steps',
          title: 'Next 7 days',
          steps: [
            'Capture missing user profile details.',
            'Rank recommendations by fit and deadline.',
            'Show documents needed for each item.',
            'Save selected recommendations for follow-up.'
          ]
        }
      ]
    };
  }

  if (normalized.includes('marketing')) {
    return {
      content: 'AI in Marketing can automate copywriting, generate campaign variants, and personalize customer journeys.',
      blocks: [
        {
          type: 'cards',
          title: 'Opportunity options',
          cards: [
            { title: 'Content repurposing', description: 'Turn one campaign brief into multiple channel drafts.', source: 'Marketing workflow audit', cta: 'Build workflow', meta: { Fit: '88%', Effort: 'Low' } },
            { title: 'Audience personalization', description: 'Generate tailored messages by customer segment.', source: 'CRM segments', cta: 'Compare segments', meta: { Fit: '82%', Effort: 'Medium' } }
          ]
        }
      ]
    };
  }

  return {
    content: "I can turn this into a structured recommendation once I have enough context. Share the user's goal, location, constraints, documents, or target outcome.",
    blocks: [
      {
        type: 'list',
        title: 'Useful details to add',
        items: [
          'Who the user is and what they need',
          'Location, income, education, skills, or category if relevant',
          'Deadline, documents, budget, or eligibility constraints',
          'What output you want: roadmap, comparison, benefits, or next actions'
        ]
      }
    ]
  };
}

export const chatService = {
  getChats: async (limit?: number): Promise<ChatSession[]> => {
    try {
      const query = limit ? `?limit=${limit}` : '';
      const res = await api.get<ChatSession[]>(`/chats${query}`);
      if (res && Array.isArray(res)) return res;
      const chats = readStoredChats();
      return limit ? chats.slice(0, limit) : chats;
    } catch {
      const chats = readStoredChats();
      return limit ? chats.slice(0, limit) : chats;
    }
  },

  createChat: async (title: string): Promise<ChatSession> => {
    try {
      const res = await api.post<ChatSession>('/chats', { title });
      if (res && res.id) return res;
      throw new Error('Invalid chat response');
    } catch {
      const now = new Date().toISOString();
      const newChat: ChatSession = {
        id: `chat_${Date.now()}`,
        title,
        createdAt: now,
        updatedAt: now
      };
      const chats = readStoredChats();
      const messages = readStoredMessages();
      writeStoredChats([newChat, ...chats]);
      writeStoredMessages({ ...messages, [newChat.id]: [] });
      return newChat;
    }
  },

  deleteChat: async (chatId: string): Promise<void> => {
    try {
      await api.delete(`/chats/${chatId}`);
    } catch {
      const chats = readStoredChats().filter(chat => chat.id !== chatId);
      const messages = readStoredMessages();
      const { [chatId]: _removed, ...nextMessages } = messages;
      writeStoredChats(chats);
      writeStoredMessages(nextMessages);
    }
  },

  getChatMessages: async (chatId: string): Promise<Message[]> => {
    try {
      const res = await api.get<Message[]>(`/chats/${chatId}/messages`);
      if (res && Array.isArray(res)) return res;
      return readStoredMessages()[chatId] || [];
    } catch {
      return readStoredMessages()[chatId] || [];
    }
  },

  sendMessage: async (chatId: string, content: string): Promise<Message> => {
    try {
      const res = await api.post<Message>(`/chats/${chatId}/messages`, { content });
      if (res && res.id) return res;
      throw new Error('Invalid message response');
    } catch {
      const messages = readStoredMessages();
      const userMsg: Message = {
        id: `msg_u_${Date.now()}`,
        chatId,
        sender: 'user',
        content,
        createdAt: new Date().toISOString()
      };
      const nextMessages = [...(messages[chatId] || []), userMsg];
      writeStoredMessages({ ...messages, [chatId]: nextMessages });

      const existingMessages = messages[chatId] || [];
      if (existingMessages.length === 0) {
        touchChat(chatId, content.slice(0, 42));
      } else {
        touchChat(chatId);
      }
      return userMsg;
    }
  },


  streamBotResponse: async (
    chatId: string,
    query: string,
    onUpdate: (message: Message) => void
  ): Promise<Message> => {
    const response = buildMockAssistantResponse(query);
    const finalMessage: Message = {
      id: `msg_b_${Date.now()}`,
      chatId,
      sender: 'assistant',
      content: response.content,
      createdAt: new Date().toISOString(),
      blocks: response.blocks
    };

    const words = response.content.split(' ');
    let visibleText = '';
    const draftMessage: Message = { ...finalMessage, content: '', blocks: [] };

    for (let index = 0; index < words.length; index += 1) {
      await new Promise(resolve => setTimeout(resolve, index === 0 ? 120 : 38));
      visibleText = `${visibleText}${index === 0 ? '' : ' '}${words[index]}`;
      onUpdate({ ...draftMessage, content: visibleText, blocks: [] });
    }

    const visibleBlocks: AIBlock[] = [];
    for (const block of response.blocks || []) {
      await new Promise(resolve => setTimeout(resolve, 180));
      visibleBlocks.push(block);
      onUpdate({ ...draftMessage, content: response.content, blocks: [...visibleBlocks] });
    }

    const messages = readStoredMessages();
    writeStoredMessages({
      ...messages,
      [chatId]: [...(messages[chatId] || []), finalMessage]
    });
    touchChat(chatId);
    return finalMessage;
  },

  getBotResponse: async (chatId: string, query: string): Promise<Message> => {
    return new Promise((resolve) => {
      setTimeout(() => {
        const response = buildMockAssistantResponse(query);

        const botMsg: Message = {
          id: `msg_b_${Date.now()}`,
          chatId,
          sender: 'assistant',
          content: response.content,
          createdAt: new Date().toISOString(),
          blocks: response.blocks
        };
        const messages = readStoredMessages();
        writeStoredMessages({
          ...messages,
          [chatId]: [...(messages[chatId] || []), botMsg]
        });
        touchChat(chatId);
        resolve(botMsg);
      }, 1000);
    });
  }
};
