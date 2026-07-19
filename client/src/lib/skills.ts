const skillGroups = [
  ['BCA', 'MCA', 'BSc IT', 'BTech', 'Diploma', 'ITI', '12th Pass', 'Graduate', 'Post Graduate'],
  ['Computer basics', 'Typing', 'Data entry', 'MS Office', 'Word', 'Excel', 'PowerPoint', 'Google Docs', 'Google Sheets', 'Email writing'],
  ['HTML', 'CSS', 'JavaScript', 'TypeScript', 'React', 'Next.js', 'Vue.js', 'Angular', 'Tailwind CSS', 'Bootstrap'],
  ['Node.js', 'Express.js', 'Python', 'Django', 'Flask', 'FastAPI', 'Java', 'Spring Boot', 'PHP', 'Laravel'],
  ['C', 'C++', 'C#', '.NET', 'Go', 'Rust', 'Kotlin', 'Swift', 'Dart', 'Flutter', 'React Native'],
  ['SQL', 'MySQL', 'PostgreSQL', 'MongoDB', 'Firebase', 'Supabase', 'Redis', 'Prisma', 'Database design'],
  ['Git', 'GitHub', 'GitLab', 'Docker', 'Linux', 'Command line', 'REST API', 'GraphQL', 'Postman'],
  ['UI design', 'UX design', 'Figma', 'Canva', 'Wireframing', 'Prototyping', 'Design systems', 'Responsive design'],
  ['Digital marketing', 'SEO', 'Social media marketing', 'Content writing', 'Copywriting', 'Video editing', 'Graphic design'],
  ['Sales', 'Lead generation', 'CRM', 'Customer support', 'Telecalling', 'Client handling', 'Negotiation', 'Retail sales'],
  ['Accounting', 'Tally', 'GST basics', 'Bookkeeping', 'Invoice management', 'Banking basics', 'Financial literacy'],
  ['Teaching', 'Tutoring', 'Lesson planning', 'Public speaking', 'Presentation', 'Training', 'Mentoring'],
  ['Research', 'Documentation', 'Report writing', 'Problem solving', 'Critical thinking', 'Analytical thinking'],
  ['Communication', 'English speaking', 'Hindi communication', 'Writing', 'Teamwork', 'Leadership', 'Time management'],
  ['AI tools', 'Prompt writing', 'ChatGPT', 'Gemini', 'Automation', 'No-code tools', 'Zapier', 'Make.com'],
  ['Data analysis', 'Data visualization', 'Power BI', 'Tableau', 'Pandas', 'NumPy', 'Machine learning basics'],
  ['Cybersecurity basics', 'Networking basics', 'Cloud basics', 'AWS basics', 'Azure basics', 'Google Cloud basics'],
  ['Agriculture knowledge', 'Farmer support', 'Field survey', 'Community work', 'NGO work', 'Government schemes'],
  ['Scholarship research', 'Document collection', 'Form filling', 'DigiLocker', 'Aadhaar services', 'Online applications'],
  ['Internship ready', 'Resume writing', 'Interview preparation', 'Portfolio building', 'Freelancing', 'Remote work'],
];

export const STUDENT_SKILL_SUGGESTIONS = Array.from(new Set(skillGroups.flat())).sort((a, b) =>
  a.localeCompare(b)
);
