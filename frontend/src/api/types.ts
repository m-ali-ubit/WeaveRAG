import type { components } from '../generated/api';
export type Schema<K extends keyof components['schemas']> = components['schemas'][K];
export type Session = Schema<'SessionView'>;
export type Conversation = Schema<'ConversationView'>;
export type Grant = Schema<'GrantView'>;
export type Turn = Schema<'TurnView'>;
export type Page = 'chat' | 'sources' | 'providers' | 'activity' | 'members';
export type Persona = 'alice' | 'bob' | 'admin';
