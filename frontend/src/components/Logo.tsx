export function Mark({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <rect x="1.5" y="1.5" width="61" height="61" rx="16" fill="#10192a" stroke="#e0b15a" strokeWidth="1.6" />
      <path
        d="M15 46V22l17 15L49 22v24"
        fill="none"
        stroke="#e0b15a"
        strokeWidth="3.4"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      <path d="M22 18.5 32 12l10 6.5" fill="none" stroke="#8eb8dc" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
