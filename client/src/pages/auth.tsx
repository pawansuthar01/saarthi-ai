import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import Button from '@/components/ui/button';
import Input from '@/components/ui/input';
import OtpInput from '@/components/ui/otp-input';
import { sendOtp, verifyOtp, resendOtp } from '@/services/auth';
import { ApiError } from '@/lib/api';

type AuthStep = 'phone' | 'otp';

const OTP_LENGTH = 4;
const RESEND_SECONDS = 30;

export default function AuthPage() {
  const navigate = useNavigate();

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

    if (phone.length !== 10) {
      setPhoneError('Please enter a valid 10-digit phone number');
      return;
    }

    setLoading(true);
    try {
      await sendOtp(phone);
      setStep('otp');
      setOtp('');
      setResendTimer(RESEND_SECONDS);
    } catch (error) {
      setPhoneError(
        error instanceof ApiError ? error.message : 'Failed to send OTP. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: FormEvent) => {
    e.preventDefault();

    if (otp.length !== OTP_LENGTH) {
      setOtpError(`Please enter the ${OTP_LENGTH}-digit OTP`);
      return;
    }

    setLoading(true);
    try {
      const response = await verifyOtp(phone, otp);
      if (response.user.isNewUser) {
        navigate('/onboarding', { state: { phone } });
        return;
      }
      navigate('/chat');
    } catch (error) {
      setOtpError(
        error instanceof ApiError ? error.message : 'Invalid OTP. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (resendTimer > 0) return;
    setOtp('');
    setOtpError('');
    setResendTimer(RESEND_SECONDS);
    try {
      await resendOtp(phone);
    } catch (error) {
      setOtpError(
        error instanceof ApiError ? error.message : 'Failed to resend OTP. Please try again.'
      );
      setResendTimer(0);
    }
  };

  const handleChangeNumber = () => {
    setStep('phone');
    setOtp('');
    setOtpError('');
    setResendTimer(0);
  };

  return (
    <div className="flex min-h-screen bg-white dark:bg-slate-950">
      <div className="relative hidden w-1/2 items-center justify-center overflow-hidden bg-indigo-600 lg:flex">
        <div className="absolute -left-24 -top-24 h-96 w-96 rounded-full bg-indigo-500/50 blur-3xl" />
        <div className="absolute -bottom-24 -right-24 h-96 w-96 rounded-full bg-indigo-400/40 blur-3xl" />

        <div className="relative z-10 max-w-md px-10 text-white">
          <h1 className="text-4xl font-bold leading-tight">
            AI Opportunity Copilot
          </h1>
          <p className="mt-4 text-lg text-indigo-100">
            Discover opportunities tailored for you. Sign in securely with your
            phone number — no passwords needed.
          </p>
        </div>
      </div>

      <div className="flex w-full items-center justify-center px-4 py-12 sm:px-6 lg:w-1/2">
        <div className="w-full max-w-sm">
          {step === 'phone' ? (
            <form
              key="phone"
              onSubmit={handleSendOtp}
              className="animate-slide-up-fade-in space-y-6"
            >
              <div>
                <h2 className="text-2xl font-bold text-slate-900 dark:text-white">
                  Welcome 👋
                </h2>
                <p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400">
                  Enter your phone number to login or register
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
                hint="We'll send you a one-time password"
              />

              <Button
                type="submit"
                disabled={loading}
                className="w-full disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? 'Sending OTP...' : 'Continue'}
              </Button>
            </form>
          ) : (
            <form
              key="otp"
              onSubmit={handleVerifyOtp}
              className="animate-slide-up-fade-in space-y-6"
            >
              <div>
                <h2 className="text-2xl font-bold text-slate-900 dark:text-white">
                  Verify OTP
                </h2>
                <p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400">
                  Enter the {OTP_LENGTH}-digit code sent to{' '}
                  <span className="font-medium text-slate-700 dark:text-slate-200">
                    +91 {phone}
                  </span>{' '}
                  <button
                    type="button"
                    onClick={handleChangeNumber}
                    className="cursor-pointer font-medium text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    Change
                  </button>
                </p>
              </div>

              <OtpInput
                length={OTP_LENGTH}
                value={otp}
                onChange={(value) => {
                  setOtp(value);
                  setOtpError('');
                }}
                error={otpError}
              />

              <Button
                type="submit"
                disabled={loading || otp.length !== OTP_LENGTH}
                className="w-full disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? 'Verifying...' : 'Verify & Continue'}
              </Button>

              <p className="text-center text-sm text-slate-500 dark:text-slate-400">
                Didn't receive the code?{' '}
                {resendTimer > 0 ? (
                  <span>
                    Resend in{' '}
                    <span className="font-medium text-slate-700 dark:text-slate-200">
                      {resendTimer}s
                    </span>
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={handleResendOtp}
                    className="cursor-pointer font-medium text-indigo-600 hover:underline dark:text-indigo-400"
                  >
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
