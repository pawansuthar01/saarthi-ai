import { API_BASE_URL, api, ApiError } from '@/lib/api';
import { getAuthToken } from '@/lib/auth';

export interface ChatSession {
  id: string;
  title: string;
  description: string;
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
  | {
      type: 'questions';
      title?: string;
      description?: string;
      questions: Array<{ question: string; options?: string[]; placeholder?: string }>;
    }
  | { type: 'steps'; title?: string; steps: string[] }
  | { type: 'summary'; title?: string; fields: Array<{ label: string; value: string }> };

export interface Message {
  id: string;
  chatId: string;
  sender: 'user' | 'assistant';
  content: string;
  createdAt: string;
  blocks?: AIBlock[];
  attachments?: ChatAttachment[];
}

export interface ChatAttachment { id: string; name: string; mimeType: string; kind: 'image' | 'document' | 'code' | 'spreadsheet' | 'archive'; size: number; status: 'uploaded' | 'ready' | 'failed'; error?: string; }

type StreamChunk =
  | { type: 'agent_started'; run_id: string }
  | { type: 'plan_ready'; plan: { tool_calls?: Array<{ tool_name: string }> } }
  | { type: 'tool_result'; result: { tool_name: string; status: string } }
  | { type: 'response_started' }
  | { type: 'content'; content: string }
  | { type: 'block'; block: AIBlock }
  | { type: 'error'; error: string }
  | { type: 'done'; response: { content: string; blocks?: AIBlock[]; provider?: string; model?: string } }
  | { type: 'attachment_reading'; attachments: Array<{ name: string; kind: string; status: string }> };

function takeStreamEvents(buffer: string, flush = false): [string[], string] {
  const normalized = buffer.replace(/\r\n/g, '\n');
  const events = normalized.split('\n\n');
  const remainder = flush ? '' : (events.pop() || '');
  return [flush ? events.filter(Boolean) : events, remainder];
}

function streamChunkFromEvent(event: string): StreamChunk | null {
  const payload = event
    .split('\n')
    .filter(line => line.startsWith('data:'))
    .map(line => line.slice(5).trimStart())
    .join('\n')
    .trim();
  return payload ? JSON.parse(payload) as StreamChunk : null;
}

async function parseStreamError(response: Response): Promise<never> {
  const data = await response.json().catch(() => null);
  const message =
    (data as { detail?: string; message?: string })?.detail ||
    (data as { message?: string })?.message ||
    `Request failed with status ${response.status}`;
  throw new ApiError(message, response.status, data);
}

export const chatService = {
  getChats: async (limit?: number): Promise<ChatSession[]> => {
    const query = `?limit=${limit ?? 50}`;
    return api.get<ChatSession[]>(`/chats${query}`);
  },

  createChat: async (title: string): Promise<ChatSession> => {
    return api.post<ChatSession>('/chats', { title });
  },

  deleteChat: async (chatId: string): Promise<void> => {
    await api.delete(`/chats/${chatId}`);
  },

  getChatMessages: async (chatId: string): Promise<Message[]> => {
    return api.get<Message[]>(`/chats/${chatId}/messages`);
  },

  uploadAttachments: async (chatId: string, files: File[], onProgress?: (percent: number) => void): Promise<ChatAttachment[]> => {
    const token = getAuthToken();
    const body = new FormData(); files.forEach(file => body.append('files', file));
    return new Promise((resolve, reject) => {
      const request = new XMLHttpRequest();
      request.open('POST', API_BASE_URL + '/chats/' + chatId + '/attachments');
      if (token) request.setRequestHeader('Authorization', 'Bearer ' + token);
      request.upload.onprogress = event => { if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100)); };
      request.onerror = () => reject(new ApiError('Attachment upload failed', request.status || 0));
      request.onload = () => {
        let data: unknown = null; try { data = JSON.parse(request.responseText); } catch { /* no JSON */ }
        if (request.status < 200 || request.status >= 300) { reject(new ApiError((data as { detail?: string })?.detail || 'Attachment upload failed', request.status, data)); return; }
        resolve(data as ChatAttachment[]);
      };
      request.send(body);
    });
  },

  downloadAttachment: async (chatId: string, attachmentId: string): Promise<Blob> => {
    const token = getAuthToken();
    const response = await fetch(`${API_BASE_URL}/chats/${chatId}/attachments/${attachmentId}/download`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
    if (!response.ok) throw new ApiError('Attachment preview is unavailable', response.status);
    return response.blob();
  },

  streamBotResponse: async (
    chatId: string,
    query: string,
    onUpdate: (message: Message) => void,
    onProgress?: (label: string) => void,
    signal?: AbortSignal,
    attachmentIds: string[] = [],
  ): Promise<Message> => {
    const token = getAuthToken();
    const response = await fetch(`${API_BASE_URL}/chats/${chatId}/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ content: query, attachmentIds }),
      signal,
    });

    if (!response.ok || !response.body) {
      return parseStreamError(response);
    }

    const decoder = new TextDecoder();
    const reader = response.body.getReader();
    const draft: Message = {
      id: `assistant-${Date.now()}`,
      chatId,
      sender: 'assistant',
      content: '',
      createdAt: new Date().toISOString(),
      blocks: [],
    };
    let buffer = '';
    let finalMessage = draft;

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const parsed = takeStreamEvents(buffer);
        const events = parsed[0];
        buffer = parsed[1];

        for (const event of events) {
          const chunk = streamChunkFromEvent(event);
          if (!chunk) continue;
          if (chunk.type === 'agent_started') {
            onProgress?.('Understanding your request');
            continue;
          }
          if (chunk.type === 'plan_ready') {
            const toolName = chunk.plan.tool_calls?.[0]?.tool_name || '';
            onProgress?.(progressForTool(toolName));
            continue;
          }
          if (chunk.type === 'attachment_reading') {
            const attachments = chunk.attachments || [];
            const kinds = new Set(attachments.map((attachment: { kind?: string }) => attachment.kind));
            onProgress?.(kinds.has('image') ? 'Analyzing images...' : kinds.has('spreadsheet') ? 'Processing spreadsheet...' : kinds.has('code') ? 'Understanding code...' : `Reading ${attachments.length} uploaded file${attachments.length === 1 ? '' : 's'}...`);
          }
          if (chunk.type === 'tool_result') {
            onProgress?.(chunk.result.status === 'success' ? 'Reviewing verified information' : 'Preparing the next step');
            continue;
          }
          if (chunk.type === 'response_started') {
            onProgress?.('Preparing a clear response');
            continue;
          }
          if (chunk.type === 'error') {
            throw new Error(chunk.error || 'Something went wrong. Please try again.');
          }
          if (chunk.type === 'content') {
            finalMessage = { ...finalMessage, content: chunk.content };
            onUpdate(finalMessage);
          }
          if (chunk.type === 'block') {
            finalMessage = { ...finalMessage, blocks: [...(finalMessage.blocks || []), chunk.block] };
            onUpdate(finalMessage);
          }
          if (chunk.type === 'done') {
            finalMessage = {
              ...finalMessage,
              content: chunk.response.content,
              blocks: chunk.response.blocks || finalMessage.blocks || [],
            };
            onUpdate(finalMessage);
          }
        }
      }
      buffer += decoder.decode();
      const [remainingEvents] = takeStreamEvents(buffer, true);
      for (const event of remainingEvents) {
        const chunk = streamChunkFromEvent(event);
        if (!chunk) continue;
        if (chunk.type === 'error') throw new Error(chunk.error || 'Something went wrong. Please try again.');
        if (chunk.type === 'content') finalMessage = { ...finalMessage, content: chunk.content };
        if (chunk.type === 'block') finalMessage = { ...finalMessage, blocks: [...(finalMessage.blocks || []), chunk.block] };
        if (chunk.type === 'done') {
          finalMessage = { ...finalMessage, content: chunk.response.content, blocks: chunk.response.blocks || finalMessage.blocks || [] };
        }
        if (chunk.type === 'content' || chunk.type === 'block' || chunk.type === 'done') onUpdate(finalMessage);
      }
    } finally {
      reader.releaseLock();
    }

    if (!finalMessage.content && !finalMessage.blocks?.length) {
      throw new Error('The response ended before completion. Please try again.');
    }
    return finalMessage;
  },

  retryBotResponse: async (
    chatId: string,
    onUpdate: (message: Message) => void,
    onProgress?: (label: string) => void,
    signal?: AbortSignal,
  ): Promise<Message> => {
    const token = getAuthToken();
    const response = await fetch(`${API_BASE_URL}/chats/${chatId}/retry`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({}),
      signal,
    });
    if (!response.ok || !response.body) return parseStreamError(response);

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    const draft: Message = { id: `assistant-${Date.now()}`, chatId, sender: 'assistant', content: '', createdAt: new Date().toISOString(), blocks: [] };
    let buffer = '';
    let finalMessage = draft;
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parsed = takeStreamEvents(buffer);
        const events = parsed[0];
        buffer = parsed[1];
        for (const event of events) {
          const chunk = streamChunkFromEvent(event);
          if (!chunk) continue;
          if (chunk.type === 'agent_started') {
            onProgress?.('Understanding your request');
            continue;
          }
          if (chunk.type === 'plan_ready') {
            onProgress?.(progressForTool(chunk.plan.tool_calls?.[0]?.tool_name || ''));
            continue;
          }
          if (chunk.type === 'tool_result') {
            onProgress?.(chunk.result.status === 'success' ? 'Reviewing verified information' : 'Preparing the next step');
            continue;
          }
          if (chunk.type === 'response_started') {
            onProgress?.('Preparing a clear response');
            continue;
          }
          if (chunk.type === 'error') throw new Error(chunk.error || 'Something went wrong. Please try again.');
          if (chunk.type === 'content') {
            finalMessage = { ...finalMessage, content: chunk.content };
            onUpdate(finalMessage);
          }
          if (chunk.type === 'block') {
            finalMessage = { ...finalMessage, blocks: [...(finalMessage.blocks || []), chunk.block] };
            onUpdate(finalMessage);
          }
          if (chunk.type === 'done') {
            finalMessage = { ...finalMessage, content: chunk.response.content, blocks: chunk.response.blocks || finalMessage.blocks || [] };
            onUpdate(finalMessage);
          }
        }
      }
      buffer += decoder.decode();
      const [remainingEvents] = takeStreamEvents(buffer, true);
      for (const event of remainingEvents) {
        const chunk = streamChunkFromEvent(event);
        if (!chunk) continue;
        if (chunk.type === 'error') throw new Error(chunk.error || 'Something went wrong. Please try again.');
        if (chunk.type === 'content') finalMessage = { ...finalMessage, content: chunk.content };
        if (chunk.type === 'block') finalMessage = { ...finalMessage, blocks: [...(finalMessage.blocks || []), chunk.block] };
        if (chunk.type === 'done') finalMessage = { ...finalMessage, content: chunk.response.content, blocks: chunk.response.blocks || finalMessage.blocks || [] };
        if (chunk.type === 'content' || chunk.type === 'block' || chunk.type === 'done') onUpdate(finalMessage);
      }
    } finally {
      reader.releaseLock();
    }
    if (!finalMessage.content && !finalMessage.blocks?.length) throw new Error('The response ended before completion. Please try again.');
    return finalMessage;
  },
};

function progressForTool(toolName: string): string {
  if (toolName === 'web_search') return 'Searching the web';
  if (toolName === 'fetch_webpage') return 'Reading the requested webpage';

  // Provider tools - candidate management
  if (toolName === 'search_matching_candidates') return 'Finding matching candidates';
  if (toolName === 'get_applications') return 'Loading applications';
  if (toolName === 'compare_candidates') return 'Comparing candidates';
  if (toolName === 'shortlist_candidate') return 'Shortlisting candidate';
  if (toolName === 'update_application_status') return 'Updating application status';
  if (toolName === 'send_candidate_notification') return 'Sending notification';

  // Provider tools - opportunity management
  if (toolName === 'create_opportunity_draft') return 'Creating opportunity draft';
  if (toolName === 'update_opportunity_draft') return 'Updating opportunity';
  if (toolName === 'analyze_opportunity_completeness') return 'Checking completeness';
  if (toolName === 'configure_matching_rules') return 'Configuring matching rules';
  if (toolName === 'preview_opportunity') return 'Loading preview';
  if (toolName.includes('publish')) return 'Publishing opportunity';
  if (toolName === 'list_my_opportunities') return 'Loading your opportunities';
  if (toolName === 'close_opportunity') return 'Closing opportunity';
  if (toolName === 'set_opportunity_status') return 'Updating status';
  if (toolName.includes('delete_opportunity')) return 'Deleting opportunity';

  // Seeker tools - opportunity search
  if (toolName.startsWith('search_')) return 'Searching opportunities';

  // Qualification tools
  if (toolName === 'start_qualification') return 'Starting application process';
  if (toolName === 'collect_qualification') return 'Saving your information';
  if (toolName === 'request_document') return 'Checking required documents';
  if (toolName === 'verify_document') return 'Verifying your document';
  if (toolName === 'confirm_application') return 'Submitting application';
  if (toolName === 'decline_opportunity') return 'Recording preference';
  if (toolName === 'get_qualification_status') return 'Checking progress';
  if (toolName === 'get_recruitment_context') return 'Loading your details';

  // Profile and memory tools
  if (toolName === 'update_user_profile') return 'Updating your profile';
  if (toolName === 'get_user_profile') return 'Loading your profile';
  if (toolName === 'save_memory') return 'Saving your preference';
  if (toolName === 'get_memory') return 'Loading saved information';
  if (toolName.includes('chat_history')) return 'Reviewing conversation';
  if (toolName.includes('match') || toolName.includes('candidate')) return 'Processing candidates';

  return 'Processing';
}
