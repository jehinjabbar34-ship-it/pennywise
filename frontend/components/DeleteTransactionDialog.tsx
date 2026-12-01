'use client';

import {useEffect, useRef, useState} from 'react';
import {Trash2, X} from 'lucide-react';

type Props = {
  title?: string;
  description?: string;
  confirmLabel?: string;
  transaction: {note?: string; category: string; recurring: string};
  amount: string;
  date: string;
  onCancel: () => void;
  onDelete: () => Promise<void>;
};

export default function DeleteTransactionDialog({transaction, amount, date, onCancel, onDelete, title='Delete this transaction?', description='This transaction will be permanently removed from your records. This action cannot be undone.', confirmLabel='Delete transaction'}: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const submitting = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const trigger = document.activeElement as HTMLElement | null;
    const element = dialog.current;
    element?.showModal();
    cancel.current?.focus();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      element?.close();
      document.body.style.overflow = overflow;
      if (trigger?.isConnected) trigger.focus();
    };
  }, []);

  async function remove() {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError('');
    try {
      await onDelete();
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Unable to delete this transaction. Please try again.');
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return (
    <dialog ref={dialog} className="delete-dialog" aria-labelledby="delete-title" aria-describedby="delete-description" aria-busy={busy}
      onCancel={event => {event.preventDefault(); if (!submitting.current) onCancel();}}>
      <div className="split">
        <span className="delete-dialog-icon"><Trash2 size={23}/></span>
        <button className="icon-btn" aria-label="Close confirmation" disabled={busy} onClick={onCancel}><X size={20}/></button>
      </div>
      <h2 id="delete-title">{title}</h2>
      <p id="delete-description">{description}</p>
      <div className="delete-transaction-summary">
        <div><strong>{transaction.note || transaction.category}</strong><span>{transaction.category} · {date}</span></div>
        <strong>{amount}</strong>
      </div>
      {transaction.recurring !== 'none' && <p className="hint">Deleting this recurring entry also stops future automatic entries. Past occurrences remain in your records.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="action-row">
        <button ref={cancel} className="secondary" disabled={busy} onClick={onCancel}>Cancel</button>
        <button className="primary delete-confirm" disabled={busy} onClick={remove}><Trash2 size={16}/>{busy ? 'Deleting…' : confirmLabel}</button>
      </div>
    </dialog>
  );
}
