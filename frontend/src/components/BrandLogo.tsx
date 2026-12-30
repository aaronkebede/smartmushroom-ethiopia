export function BrandLogo({ className = "w-9 h-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={className} fill="none" xmlns="http://www.w3.org/2000/svg" aria-label="SmartMushroom-Ethiopia Logo">
      <rect width="40" height="40" rx="11" fill="#1F4E3D" />
      <circle cx="20" cy="20" r="14.5" stroke="#B1D1BF" strokeWidth="1.2" strokeDasharray="3 2.5" opacity="0.7" />
      {/* Oyster mushroom layered cap */}
      <path
        d="M11 21.5C11 16 15.2 12 20.5 12C25.8 12 29.5 15.8 29.5 20.5C29.5 21.6 28.6 22.4 27.4 22.4H12.9C11.8 22.4 11 22 11 21.5Z"
        fill="#F6F4EE"
      />
      <path
        d="M14.5 18.8C16.2 16.5 18.8 15.4 21.5 15.4C23.8 15.4 25.8 16.3 27 17.8"
        stroke="#2D6A4F"
        strokeWidth="1.2"
        strokeLinecap="round"
        opacity="0.6"
      />
      {/* Stem */}
      <path d="M18.2 22.4V27.6C18.2 28.7 19.1 29.5 20.2 29.5C21.3 29.5 22.2 28.7 22.2 27.6V22.4" fill="#E3C8A8" />
      {/* Coffee-bean circular dot accent */}
      <ellipse cx="27.2" cy="27.2" rx="3.2" ry="2.2" transform="rotate(-35 27.2 27.2)" fill="#B47B44" />
      <path d="M25.4 28.3C26.5 27.3 27.8 26.8 29 26.2" stroke="#1F4E3D" strokeWidth="0.9" strokeLinecap="round" />
    </svg>
  );
}

