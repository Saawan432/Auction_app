import React, { useState } from 'react';
import {
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonModal,
  IonSpinner,
  IonTitle,
  IonToolbar,
} from '@ionic/react';
import { Sparkles, Search, X } from 'lucide-react';
import { aiApi } from '@/services/api';
import { AuctionSummary } from '@/types/api';
import { AuctionCard } from './AuctionCard';

interface AISearchModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const EXAMPLE_PROMPTS = [
  'Find laptops under ₹40,000 ending today',
  'Watches under ₹2,50,000',
  'Espresso machine or home gear',
];

export const AISearchModal: React.FC<AISearchModalProps> = ({ isOpen, onClose }) => {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [data, setData] = useState<{
    interpreted_filters: Record<string, unknown>;
    explanation: string;
    provider: string;
    model: string;
    results: AuctionSummary[];
  } | null>(null);

  const runSearch = async (text: string) => {
    if (!text.trim()) return;
    setLoading(true);
    setError('');
    try {
      const res = await aiApi.search(text.trim());
      setData(res);
    } catch {
      setError('AI search is temporarily unavailable. You can still use standard marketplace filters.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <IonModal isOpen={isOpen} onDidDismiss={onClose}>
      <IonHeader>
        <IonToolbar>
          <IonTitle className="text-base font-semibold">
            <span className="inline-flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-indigo-600" />
              AI Auction Assistant
            </span>
          </IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={onClose} aria-label="Close AI Search">
              <X className="h-5 w-5" />
            </IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>

      <IonContent className="ion-padding">
        <div className="mx-auto max-w-4xl space-y-5 py-2">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Describe what you are looking for in natural language. Our assistant translates your request into
            structured marketplace filters and fetches verified listings from PostgreSQL.
          </p>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              runSearch(query);
            }}
            className="flex gap-2"
          >
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g., Find laptops under ₹40,000 ending today"
              className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? <IonSpinner name="crescent" className="h-4 w-4" /> : <Search className="h-4 w-4" />}
              Search
            </button>
          </form>

          <div className="flex flex-wrap gap-2">
            {EXAMPLE_PROMPTS.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => {
                  setQuery(p);
                  runSearch(p);
                }}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                {p}
              </button>
            ))}
          </div>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
              {error}
            </div>
          )}

          {data && (
            <div className="space-y-4">
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-4 dark:border-indigo-900 dark:bg-indigo-950/40">
                <div className="mb-1 flex items-center justify-between text-xs font-medium text-indigo-700 dark:text-indigo-300">
                  <span>AI Interpretation ({data.provider} / {data.model})</span>
                </div>
                <p className="text-sm text-slate-800 dark:text-slate-200">{data.explanation}</p>
              </div>

              {data.results.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
                  No matching live or upcoming auctions found. Try broadening your price or keywords.
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3" onClick={onClose}>
                  {data.results.map((auction) => (
                    <AuctionCard key={auction.id} auction={auction} />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </IonContent>
    </IonModal>
  );
};
