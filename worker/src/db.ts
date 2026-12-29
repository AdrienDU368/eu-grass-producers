// Accès Neon via le pilote HTTP (@neondatabase/serverless).
// Requêtes paramétrées uniquement ; jamais de secret ni de donnée personnelle dans les logs.
import { neon } from '@neondatabase/serverless';
import type { Env } from './env.js';

export type Row = Record<string, unknown>;

export interface Statement {
  text: string;
  params?: unknown[];
}

export interface Db {
  query<T extends Row = Row>(text: string, params?: unknown[]): Promise<T[]>;
  queryOne<T extends Row = Row>(text: string, params?: unknown[]): Promise<T | null>;
  /** Toutes les requêtes dans UNE transaction Postgres (le réglage local egp.actor y reste valable). */
  transaction(statements: Statement[]): Promise<void>;
  /** set_config('egp.actor', …) local + requêtes, dans une seule transaction. */
  withActor(actor: 'ADMIN' | 'PRODUCER', statements: Statement[]): Promise<void>;
}

/** Erreur métier sûre : seuls les codes EGP_* écrits par la base peuvent remonter (sans valeurs). */
export class DbBusinessError extends Error {
  readonly code: string;
  constructor(code: string) {
    super(code);
    this.code = code;
  }
}

function toBusinessError(err: unknown): Error {
  const raw = err instanceof Error ? err.message : '';
  const match = raw.match(/EGP_[A-Z0-9_]+/);
  const code = (err as { code?: unknown } | null)?.code;
  // On ne journalise que des codes, jamais le message complet (il peut contenir des valeurs).
  console.error(`db_error code=${typeof code === 'string' ? code : 'unknown'}`);
  if (match) return new DbBusinessError(match[0]);
  return new Error('Erreur de base de données.');
}

function buildDb(url: string): Db {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- le pilote est typé, on reste sur son API publique.
  const sql = neon(url) as any;

  const query = async <T extends Row>(text: string, params: unknown[] = []): Promise<T[]> => {
    try {
      const rows = await sql.query(text, params);
      return rows as T[];
    } catch (err) {
      throw toBusinessError(err);
    }
  };

  const transaction = async (statements: Statement[]): Promise<void> => {
    if (statements.length === 0) return;
    try {
      await sql.transaction((txn: any) => statements.map((s) => txn.query(s.text, s.params ?? [])));
    } catch (err) {
      throw toBusinessError(err);
    }
  };

  return {
    query,
    async queryOne<T extends Row>(text: string, params: unknown[] = []): Promise<T | null> {
      const rows = await query<T>(text, params);
      return rows[0] ?? null;
    },
    transaction,
    async withActor(actor, statements) {
      await transaction([
        { text: `select set_config('egp.actor', $1, true)`, params: [actor] },
        ...statements,
      ]);
    },
  };
}

export function createDb(env: Env): Db {
  const url = env.DATABASE_URL_WORKER;
  if (!url || typeof url !== 'string' || url.length === 0) {
    throw new Error('Base de données non configurée.');
  }
  return buildDb(url);
}
