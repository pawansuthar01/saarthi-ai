import React, { useState, useEffect } from 'react';
import { profileService, UserProfile } from '@/services/profile';
import { User, Mail, Briefcase, Building, Calendar, Check } from 'lucide-react';
import Button from '@/components/ui/button';

export default function ProfilePage() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [role, setRole] = useState('');
  const [company, setCompany] = useState('');
  
  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  useEffect(() => {
    async function loadProfile() {
      const data = await profileService.getProfile();
      setProfile(data);
      setName(data.name);
      setEmail(data.email);
      setRole(data.role);
      setCompany(data.company);
    }
    loadProfile();
  }, []);

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;

    setIsSaving(true);
    setSaveSuccess(false);

    try {
      const updated = await profileService.updateProfile({
        name,
        email,
        role,
        company
      });
      setProfile(updated);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err) {
      console.error('Error updating profile:', err);
    } finally {
      setIsSaving(false);
    }
  };

  if (!profile) {
    return (
      <div className="flex items-center justify-center min-h-[calc(100vh-80px)] bg-blue-50 dark:bg-zinc-950">
        <p className="text-blue-500 text-sm">Loading profile info...</p>
      </div>
    );
  }

  const initials = profile.name
    .split(' ')
    .map(part => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-[calc(100vh-80px)] bg-blue-50 dark:bg-zinc-950 px-6 py-10 transition-colors duration-300">
      <div className="max-w-4xl mx-auto flex flex-col md:flex-row gap-8 items-start">
        
        <div className="w-full md:w-80 p-6 rounded-2xl border border-blue-100 dark:border-zinc-800 bg-white dark:bg-zinc-900 text-center flex flex-col items-center gap-4 animate-fade-in">
          {profile.avatar ? (
            <img
              src={profile.avatar}
              alt={profile.name}
              className="w-28 h-28 rounded-full object-cover border-2 border-blue-600 shadow-sm"
            />
          ) : (
            <div className="w-28 h-28 rounded-full border-2 border-blue-600 bg-blue-600 text-white shadow-sm flex items-center justify-center text-3xl font-bold dark:bg-zinc-800">
              {initials}
            </div>
          )}
          <div>
            <h2 className="text-lg font-bold text-blue-950 dark:text-white leading-tight">
              {profile.name}
            </h2>
            <p className="text-xs text-blue-500 mt-1 font-semibold">
              {profile.role}
            </p>
          </div>
          <div className="w-full border-t border-blue-100 dark:border-zinc-800 my-2" />
          <div className="w-full text-left space-y-3.5">
            <div className="flex items-center gap-3 text-xs text-blue-700 dark:text-zinc-400">
              <Building className="w-4 h-4 text-blue-400" />
              <span>{profile.company}</span>
            </div>
            <div className="flex items-center gap-3 text-xs text-blue-700 dark:text-zinc-400">
              <Calendar className="w-4 h-4 text-blue-400" />
              <span>Joined {profile.joinedAt}</span>
            </div>
          </div>
        </div>

        <div className="flex-1 w-full p-8 rounded-2xl border border-blue-100 dark:border-zinc-800 bg-white dark:bg-zinc-900">
          <h3 className="text-xl font-bold text-blue-950 dark:text-white mb-6">
            Account Settings
          </h3>

          <form onSubmit={handleUpdate} className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
              <div className="space-y-2">
                <label className="text-xs font-bold text-blue-500 dark:text-zinc-400 block" htmlFor="name-input">
                  Full Name
                </label>
                <div className="relative">
                  <span className="absolute left-3 top-3 text-blue-400">
                    <User className="w-4 h-4" />
                  </span>
                  <input
                    id="name-input"
                    type="text"
                    value={name}
                    onChange={e => setName(e.target.value)}
                    className="w-full py-2.5 pl-10 pr-4 text-sm rounded-lg bg-blue-50 dark:bg-zinc-950 border border-blue-100 dark:border-zinc-800 text-blue-950 dark:text-zinc-200 focus:outline-none focus:border-blue-600 transition"
                    required
                  />
                </div>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-bold text-blue-500 dark:text-zinc-400 block" htmlFor="email-input">
                  Email Address
                </label>
                <div className="relative">
                  <span className="absolute left-3 top-3 text-blue-400">
                    <Mail className="w-4 h-4" />
                  </span>
                  <input
                    id="email-input"
                    type="email"
                    value={email}
                    onChange={e => setEmail(e.target.value)}
                    className="w-full py-2.5 pl-10 pr-4 text-sm rounded-lg bg-blue-50 dark:bg-zinc-950 border border-blue-100 dark:border-zinc-800 text-blue-950 dark:text-zinc-200 focus:outline-none focus:border-blue-600 transition"
                    required
                  />
                </div>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-bold text-blue-500 dark:text-zinc-400 block" htmlFor="role-input">
                  Job Title
                </label>
                <div className="relative">
                  <span className="absolute left-3 top-3 text-blue-400">
                    <Briefcase className="w-4 h-4" />
                  </span>
                  <input
                    id="role-input"
                    type="text"
                    value={role}
                    onChange={e => setRole(e.target.value)}
                    className="w-full py-2.5 pl-10 pr-4 text-sm rounded-lg bg-blue-50 dark:bg-zinc-950 border border-blue-100 dark:border-zinc-800 text-blue-950 dark:text-zinc-200 focus:outline-none focus:border-blue-600 transition"
                    required
                  />
                </div>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-bold text-blue-500 dark:text-zinc-400 block" htmlFor="company-input">
                  Organization
                </label>
                <div className="relative">
                  <span className="absolute left-3 top-3 text-blue-400">
                    <Building className="w-4 h-4" />
                  </span>
                  <input
                    id="company-input"
                    type="text"
                    value={company}
                    onChange={e => setCompany(e.target.value)}
                    className="w-full py-2.5 pl-10 pr-4 text-sm rounded-lg bg-blue-50 dark:bg-zinc-950 border border-blue-100 dark:border-zinc-800 text-blue-950 dark:text-zinc-200 focus:outline-none focus:border-blue-600 transition"
                    required
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center gap-4 pt-4 border-t border-blue-100 dark:border-zinc-800">
              <Button type="submit" disabled={isSaving}>
                {isSaving ? 'Saving Changes...' : 'Save Configuration'}
              </Button>
              {saveSuccess && (
                <span className="text-xs font-semibold text-emerald-600 flex items-center gap-1.5 animate-fade-in">
                  <Check className="w-4 h-4" />
                  Configuration saved successfully!
                </span>
              )}
            </div>
          </form>
        </div>

      </div>
    </div>
  );
}
