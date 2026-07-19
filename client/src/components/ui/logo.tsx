interface LogoProps {
  className?: string;
  style?: React.CSSProperties;
}

export default function Logo({ className, style }: LogoProps) {
  return (
    <div style={style} className={`rounded-full border border-blue-500 ${className}`}>
      <img
        src="/logo.png"
        alt="Saarthi Logo"
        draggable={false}
      />
    </div>
  );
}
