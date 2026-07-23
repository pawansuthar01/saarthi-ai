import { useEffect, useState, type FormEvent } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Button from '@/components/ui/button';
import Input from '@/components/ui/input';
import OtpInput from '@/components/ui/otp-input';
import { sendOtp, verifyOtp, resendOtp } from '@/services/auth';
import { ApiError } from '@/lib/api';
import { BadgeCheck, BriefcaseBusiness, GraduationCap, Landmark } from 'lucide-react';
import Logo from '@/components/ui/logo';

type AuthStep = 'phone' | 'otp';

const OTP_LENGTH = 6;
const RESEND_SECONDS = 30;

const highlights = [
  { icon: Landmark, text: 'Find verified government benefits and central welfare schemes.' },
  { icon: GraduationCap, text: 'Access academic scholarships, fellowships, and training grants.' },
  { icon: BriefcaseBusiness, text: 'Apply directly to verified jobs, internships, and freelance projects.' },
  { icon: Logo, text: 'Get clear, step-by-step assistance in your preferred language.' },
  { icon: BadgeCheck, text: 'Track all your active applications in one simplified dashboard.' },
];

export default function AuthPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = (location.state as { from?: string } | null)?.from || '/chat';

  const [step, setStep] = useState<AuthStep>('phone');
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [phoneError, setPhoneError] = useState('');
  const [otpError, setOtpError] = useState('');
  const [loading, setLoading] = useState(false);
  const [resendTimer, setResendTimer] = useState(0);

  useEffect(() => {
    if (resendTimer <= 0) return;
    const interval = setInterval(() => setResendTimer((t) => t - 1), 1000);
    return () => clearInterval(interval);
  }, [resendTimer]);

  const handlePhoneChange = (value: string) => {
    setPhone(value.replace(/\D/g, '').slice(0, 10));
    setPhoneError('');
  };

  const handleSendOtp = async (e: FormEvent) => {
    e.preventDefault();
    if (phone.length !== 10) { setPhoneError('Please enter a valid 10-digit phone number'); return; }
    setLoading(true);
    try {
      await sendOtp(phone);
      setStep('otp'); setOtp(''); setResendTimer(RESEND_SECONDS);
    } catch (error) {
      setPhoneError(error instanceof ApiError ? error.message : 'Failed to send OTP. Please try again.');
    } finally { setLoading(false); }
  };

  const handleVerifyOtp = async (e: FormEvent) => {
    e.preventDefault();
    if (otp.length !== OTP_LENGTH) { setOtpError(`Please enter the ${OTP_LENGTH}-digit OTP`); return; }
    setLoading(true);
    try {
      const response = await verifyOtp(phone, otp);
      if (response.user.isAdmin) { navigate('/admin', { replace: true }); return; }
      if (response.user.isNewUser) { navigate('/onboarding', { state: { phone } }); return; }
      navigate(redirectTo, { replace: true });
    } catch (error) {
      setOtpError(error instanceof ApiError ? error.message : 'Invalid OTP. Please try again.');
    } finally { setLoading(false); }
  };

  const handleResendOtp = async () => {
    if (resendTimer > 0) return;
    setOtp(''); setOtpError(''); setResendTimer(RESEND_SECONDS);
    try { await resendOtp(phone); }
    catch (error) { setOtpError(error instanceof ApiError ? error.message : 'Failed to resend OTP.'); setResendTimer(0); }
  };

  return (
    <div className="flex min-h-screen bg-white dark:bg-[#06070d]">
      {/* ── Left panel ── */}
      <div className="relative hidden w-1/2 flex-col justify-between overflow-hidden bg-blue-600 px-12 py-12 lg:flex">
        {/* Logo */}
        <div className="relative z-10 flex items-center gap-3">
          <Logo className="h-11 w-11 object-contain" />
          <span className="text-lg font-extrabold tracking-tight text-white">Saarthi</span>
        </div>

        {/* Main content */}
        <div className="relative z-10">
          <h1 className="max-w-sm text-2xl font-bold leading-tight tracking-tight text-white lg:text-3xl">
            Your personal guide to every opportunity
          </h1>
          <p className="mt-4 max-w-xs text-sm leading-6 text-blue-100/90 font-normal">
            Discover verified government schemes, local scholarships, jobs, and freelance contracts tailored to your exact profile.
          </p>

          {/* Highlights */}
          <ul className="mt-8 flex flex-col gap-3">
            {highlights.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-sm text-blue-50">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue-700/60 border border-blue-500/40">
                  <Icon className="h-3.5 w-3.5 text-white" />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>

        {/* Bottom quote */}
        <div className="relative z-10 rounded-xl border border-blue-500/30 bg-blue-700/30 px-5 py-4">
          <p className="text-sm italic leading-6 text-blue-50">"Found a scholarship in 2 minutes that I would have never discovered on my own."</p>
          <p className="mt-2 text-xs font-bold text-blue-200">— Priya M., Student, Delhi</p>
        </div>
      </div>

      {/* ── Right panel ── */}
      <div className="flex w-full flex-col items-center justify-center px-6 py-12 lg:w-1/2">
        {/* Mobile logo */}
        <div className="mb-10 flex items-center gap-2.5 lg:hidden">
          <Logo className="h-10 w-10 object-contain" />
          <span className="text-base font-extrabold tracking-tight text-slate-950 dark:text-white">Saarthi</span>
        </div>

        <div className="w-full max-w-sm">
          {step === 'phone' ? (
            <form key="phone" onSubmit={handleSendOtp} className="animate-slide-up-fade-in space-y-6">
              <div>
                <h2 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
                  Welcome back 👋
                </h2>
                <p className="mt-1.5 text-sm leading-6 text-slate-500 dark:text-slate-400">
                  Enter your phone number to sign in or create an account
                </p>
              </div>

              <Input
                label="Phone Number"
                name="phone"
                type="tel"
                inputMode="numeric"
                autoComplete="tel"
                autoFocus
                placeholder="9876543210"
                prefix="+91"
                value={phone}
                onChange={(e) => handlePhoneChange(e.target.value)}
                error={phoneError}
                hint="We'll send you a one-time password via SMS"
              />

              <Button type="submit" disabled={loading} className="w-full disabled:cursor-not-allowed disabled:opacity-60">
                {loading ? 'Sending OTP...' : 'Continue'}
              </Button>

              <p className="text-center text-xs text-slate-400 dark:text-zinc-500">
                No password needed · Secure OTP login
              </p>
            </form>
          ) : (
            <form key="otp" onSubmit={handleVerifyOtp} className="animate-slide-up-fade-in space-y-6">
              <div>
                <h2 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
                  Verify OTP
                </h2>
                <p className="mt-1.5 text-sm leading-6 text-slate-500 dark:text-slate-400">
                  Enter the {OTP_LENGTH}-digit code sent to{' '}
                  <span className="font-bold text-slate-700 dark:text-slate-200">+91 {phone}</span>
                  {' '}&nbsp;
                  <button type="button" onClick={() => { setStep('phone'); setOtp(''); setOtpError(''); setResendTimer(0); }} className="font-medium text-blue-600 hover:underline dark:text-blue-400">
                    Change
                  </button>
                </p>
              </div>

              <OtpInput
                length={OTP_LENGTH}
                value={otp}
                onChange={(value) => { setOtp(value); setOtpError(''); }}
                error={otpError}
              />

              <Button type="submit" disabled={loading || otp.length !== OTP_LENGTH} className="w-full disabled:cursor-not-allowed disabled:opacity-60">
                {loading ? 'Verifying...' : 'Verify & Continue'}
              </Button>

              <p className="text-center text-sm text-slate-500 dark:text-slate-400">
                Didn't receive the code?{' '}
                {resendTimer > 0 ? (
                  <span>Resend in <span className="font-bold text-slate-700 dark:text-slate-200">{resendTimer}s</span></span>
                ) : (
                  <button type="button" onClick={handleResendOtp} className="cursor-pointer font-medium text-blue-600 hover:underline dark:text-blue-400">
                    Resend OTP
                  </button>
                )}
              </p>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
