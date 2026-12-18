import React from 'react';
import { motion } from 'framer-motion';

export function KshanButton({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  disabled,
  type = 'button',
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'accent' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
}) {
  const variants = {
    primary: 'bg-[#20211F] text-[#F3F0E8] hover:bg-[#30312E] border border-[#20211F]',
    secondary: 'bg-[#FAF8F3] text-[#20211F] hover:bg-[#EAE5D9] border border-[#20211F]/20',
    accent: 'bg-[#C56C45] text-[#FAF8F3] hover:bg-[#B25C36] border border-[#C56C45]',
    ghost: 'bg-transparent text-[#20211F] hover:bg-[#20211F]/6 border border-transparent',
    danger: 'bg-[#9E3F33] text-[#FAF8F3] hover:bg-[#843329] border border-[#9E3F33]',
  };
  const sizes = {
    sm: 'px-3 py-1.5 text-xs tracking-wide min-h-[36px]',
    md: 'px-4 py-2.5 text-sm min-h-[44px]',
    lg: 'px-6 py-3.5 text-base min-h-[48px]',
  };

  return (
    <motion.button
      type={type}
      whileTap={disabled ? undefined : { scale: 0.985 }}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 font-medium transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#526B91] disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer ${variants[variant]} ${sizes[size]} ${className}`}
      {...(rest as any)}
    >
      {children}
    </motion.button>
  );
}

export function StatusPill({
  status,
  tone,
}: {
  status: string;
  tone?: 'sage' | 'cobalt' | 'orange' | 'charcoal' | 'neutral';
}) {
  const autoTone = (): NonNullable<typeof tone> => {
    if (tone) return tone;
    const s = status.toUpperCase();
    if (
      s.includes('COMMITTED') ||
      s.includes('DELIVERED') ||
      s.includes('SETTLED') ||
      s.includes('CAPTURED') ||
      s.includes('PAID') ||
      s.includes('RECEIVED') ||
      s.includes('COMPLETED') ||
      s.includes('VERIFIED') ||
      s === 'APPROVED' ||
      s === 'RESELLABLE'
    ) {
      return 'sage';
    }
    if (
      s.includes('FAILED') ||
      s.includes('DISCREPANCY') ||
      s.includes('CANCELLED') ||
      s.includes('EXCEPTION') ||
      s.includes('DAMAGED') ||
      s.includes('EXPIRED') ||
      s.includes('DEFECTIVE')
    ) {
      return 'orange';
    }
    if (
      s.includes('TRANSIT') ||
      s.includes('ACTIVE') ||
      s.includes('PENDING') ||
      s.includes('ASSIGNED') ||
      s.includes('DISPATCHED')
    ) {
      return 'cobalt';
    }
    return 'neutral';
  };

  const styles = {
    sage: 'bg-[#89947D]/18 text-[#3F4A35] border-[#89947D]/45',
    cobalt: 'bg-[#526B91]/14 text-[#2F4566] border-[#526B91]/40',
    orange: 'bg-[#C56C45]/16 text-[#8B3E1E] border-[#C56C45]/45',
    charcoal: 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]',
    neutral: 'bg-[#B9B5AB]/25 text-[#30312E] border-[#B9B5AB]/60',
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 text-[11px] font-mono-num uppercase tracking-wider border ${styles[autoTone()]}`}
    >
      {status.replace(/_/g, ' ')}
    </span>
  );
}

export function ArchitecturalPanel({
  children,
  className = '',
  title,
  eyebrow,
  action,
}: {
  children: React.ReactNode;
  className?: string;
  title?: string;
  eyebrow?: string;
  action?: React.ReactNode;
}) {
  return (
    <section
      className={`bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 ${className}`}
    >
      {(title || eyebrow || action) && (
        <header className="flex flex-wrap items-start justify-between gap-3 pb-4 mb-4 border-b border-[#20211F]/10">
          <div>
            {eyebrow && (
              <p className="text-[11px] uppercase tracking-[0.18em] text-[#526B91] font-medium mb-1">
                {eyebrow}
              </p>
            )}
            {title && (
              <h2 className="font-display text-xl sm:text-2xl text-[#20211F] leading-tight">
                {title}
              </h2>
            )}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function FieldLabel({
  htmlFor,
  label,
  hint,
  error,
  children,
}: {
  htmlFor?: string;
  label: string;
  hint?: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={htmlFor} className="block text-xs font-semibold uppercase tracking-[0.1em] text-[#30312E]">
          {label}
        </label>
        {hint && <span className="text-[11px] text-[#30312E]/65">{hint}</span>}
      </div>
      {children}
      {error && (
        <p role="alert" className="text-xs text-[#9E3F33] font-medium">
          {error}
        </p>
      )}
    </div>
  );
}

export const inputClass =
  'w-full bg-[#F3F0E8] border border-[#20211F]/22 px-3.5 py-2.5 text-sm text-[#20211F] placeholder:text-[#30312E]/45 focus:outline-none focus:border-[#526B91] focus:bg-[#FAF8F3] transition-colors min-h-[44px]';

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="border border-dashed border-[#20211F]/20 bg-[#F3F0E8]/60 p-8 text-center">
      <h3 className="font-display text-lg text-[#20211F]">{title}</h3>
      <p className="text-sm text-[#30312E]/75 max-w-md mx-auto mt-1.5">{description}</p>
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}
