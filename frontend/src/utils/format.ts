export function formatCurrency(amount: number | string, currency = 'INR'): string {
  const num = typeof amount === 'string' ? parseFloat(amount) : amount;
  if (Number.isNaN(num)) return '₹0';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(num);
}

export function formatTimeRemaining(targetIso: string, serverOffsetMs = 0): {
  label: string;
  isUrgent: boolean;
  isExpired: boolean;
} {
  const target = new Date(targetIso).getTime();
  const now = Date.now() + serverOffsetMs;
  const diffMs = target - now;

  if (diffMs <= 0) {
    return { label: 'Ended', isUrgent: false, isExpired: true };
  }

  const totalSec = Math.floor(diffMs / 1000);
  const days = Math.floor(totalSec / 86400);
  const hours = Math.floor((totalSec % 86400) / 3600);
  const minutes = Math.floor((totalSec % 3600) / 60);
  const seconds = totalSec % 60;

  if (days > 0) {
    return { label: `${days}d ${hours}h`, isUrgent: false, isExpired: false };
  }
  const pad = (n: number) => String(n).padStart(2, '0');
  const isUrgent = totalSec < 3600;
  return {
    label: `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`,
    isUrgent,
    isExpired: false,
  };
}
