import { INDIAN_LANGUAGES } from '@/lib/languages';

interface LanguageSelectProps {
  value: string;
  onChange: (value: string) => void;
  className?: string;
}

export default function LanguageSelect({
  value,
  onChange,
  className = '',
}: LanguageSelectProps) {
  return (
    <select
      value={value}
      onChange={event => onChange(event.target.value)}
      className={className}
    >
      {INDIAN_LANGUAGES.map(language => (
        <option key={language} value={language}>
          {language}
        </option>
      ))}
    </select>
  );
}
