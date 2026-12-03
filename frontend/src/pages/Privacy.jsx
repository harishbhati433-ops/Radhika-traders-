import { Link } from "react-router-dom";
import { Logo } from "../components/Logo";
import { useContact } from "../lib/contact";

const UPDATED = "3 December 2026";

const SECTIONS = [
  ["1. Who we are", `Radhika Traders ("we", "us") is an affiliate marketing and financial-services referral business based in Agar, Madhya Pradesh, India. We operate the website www.radhikatraders.net and the Radhika Traders Android app (package net.radhikatraders.app). Owner & Founder: Harish Bhati.`],
  ["2. Information we collect", [
    "Account details: name, email address, mobile number, date of birth (optional, for account recovery), address and profile photo.",
    "KYC & payout details (only if you choose to withdraw earnings): PAN number, Aadhaar number (optional), bank account number, IFSC, UPI ID and UPI QR image. These are required by Indian law to pay commissions.",
    "Referral & lead data: when you refer someone to a campaign, we store the referred person's name, mobile number, email and the campaign they applied for, so the partner bank/broker can process the application and we can credit your commission.",
    "Usage & device data: login time, approximate location derived from IP address, browser/device type, push-notification token, and in-app activity — used for security alerts, fraud prevention and to remember trusted devices.",
    "Support messages you send us via chat, WhatsApp, email or the contact form.",
  ]],
  ["3. How we use your information", [
    "To create and run your partner account, show your dashboard, leads, wallet and statements.",
    "To pay your commissions and comply with tax/KYC laws.",
    "To forward referred leads to the relevant bank, broker or financial institution running the campaign.",
    "To send transactional emails, SMS/WhatsApp and push notifications (payout updates, lead status, campaign alerts, security alerts). You can turn off push notifications any time in your device settings.",
    "To detect duplicate or fraudulent signups and keep the platform safe.",
    "To improve our website and app.",
  ]],
  ["4. Sharing of information", [
    "Partner institutions: lead details are shared only with the bank, broker or company whose campaign the lead applied for.",
    "Service providers: we use trusted providers for hosting, email delivery, push notifications and file storage, bound by confidentiality obligations.",
    "Legal: we may disclose information if required by law, court order or to protect the rights and safety of users and the public.",
    "We never sell your personal data to anyone.",
  ]],
  ["5. Data security", `Passwords are stored as one-way hashes. Sensitive KYC fields are masked in the interface. Access to admin tools is protected by two-factor authentication and audit logs. All traffic is encrypted with HTTPS.`],
  ["6. Data retention", `We keep account data while your account is active. After deletion, we remove your profile, KYC and bank details, but retain commission/transaction records for the period required by Indian tax and accounting law (generally up to 8 years), after which they are deleted or anonymised.`],
  ["7. Your rights & account deletion", `You can view and edit your profile and KYC details any time in the app. You may request deletion of your account from the app (Profile → Delete my account) or from our public page at www.radhikatraders.net/delete-account. Requests are processed within 7 working days after verification; any pending payouts are settled first.`],
  ["8. Children", `Our services are for adults aged 18 and above. We do not knowingly collect information from children.`],
  ["9. Third-party links", `Campaign pages link to external websites of banks, brokers and government portals (e.g., Income Tax e-PAN). Their privacy policies apply once you leave our website or app.`],
  ["10. Changes to this policy", `We may update this policy from time to time. The latest version is always available at www.radhikatraders.net/privacy with the date of the last update.`],
];

export default function Privacy() {
  const contact = useContact();
  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8">
      <div className="mx-auto max-w-3xl rounded-2xl border border-slate-200 bg-white p-6 sm:p-10" data-testid="privacy-page">
        <div className="mb-6 flex items-center justify-between gap-3"><Link to="/"><Logo size="sm" /></Link><span className="text-xs text-slate-400">Last updated: {UPDATED}</span></div>
        <h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-950 sm:text-3xl">Privacy Policy</h1>
        <p className="mt-2 text-sm text-slate-500">This policy explains what information Radhika Traders collects, why, and how you can control it.</p>
        <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" data-testid="privacy-hindi-summary">
          <b>हिंदी सारांश:</b> हम आपका नाम, email, mobile, KYC/बैंक विवरण (सिर्फ़ payout के लिए) और आपके द्वारा refer किए गए leads की जानकारी रखते हैं। यह जानकारी सिर्फ़ आपके commission भुगतान, lead processing और सुरक्षा के लिए इस्तेमाल होती है — हम इसे कभी नहीं बेचते। आप कभी भी Profile से अपना account delete करने का अनुरोध कर सकते हैं।
        </div>
        <div className="mt-8 space-y-7">
          {SECTIONS.map(([h, body]) => (
            <section key={h}>
              <h2 className="font-display text-base font-bold text-slate-900 md:text-lg">{h}</h2>
              {Array.isArray(body) ? <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-slate-700">{body.map((b) => <li key={b}>{b}</li>)}</ul> : <p className="mt-2 text-sm leading-relaxed text-slate-700">{body}</p>}
            </section>
          ))}
          <section>
            <h2 className="font-display text-base font-bold text-slate-900 md:text-lg">11. Contact us</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">Radhika Traders, Bada Gawali Pura Rd, Chhawani Naka, Agar, Madhya Pradesh 465441 · Email: <a href={`mailto:${contact.support_email}`} className="font-semibold text-red-700" data-testid="privacy-email">{contact.support_email}</a> · Phone/WhatsApp: +91 {contact.support_mobile}</p>
          </section>
        </div>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link to="/delete-account" data-testid="privacy-delete-link" className="rounded-full bg-slate-900 px-5 py-2 text-sm font-bold text-white hover:bg-slate-800">Delete my account</Link>
          <Link to="/terms" className="rounded-full border border-slate-300 px-5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Partner Terms</Link>
          <Link to="/" className="rounded-full border border-slate-300 px-5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Home</Link>
        </div>
      </div>
    </div>
  );
}
