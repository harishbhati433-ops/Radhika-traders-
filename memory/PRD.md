# Radhika Traders — Affiliate Campaign Management Platform

## Original Problem Statement
Professional, secure, fully-dynamic affiliate campaign platform for Radhika Traders (Owner/Founder: Harish Bhati). Admin manages campaigns/offers, categories, referral links, customer wallets and withdrawals; customers view campaigns, get referral links, track earnings/wallet, request withdrawals and download statements. Branding: RADHIKA TRADERS · Trusted Partner for Financial Growth. Red + Gold + Black on white premium theme.

## Architecture
- **Frontend:** React (JS/JSX) + react-router + Tailwind + shadcn/ui + sonner + lucide-react. Auth via JWT Bearer token in localStorage (`rt_token`).
- **Backend:** FastAPI (`/app/backend/server.py`), modular helpers: `auth_utils.py`, `email_service.py` (Resend), `storage_service.py` (object storage). All routes under `/api`.
- **DB:** MongoDB — collections: users, otp_codes, categories, campaigns, transactions, withdrawals, files.
- **Integrations:** JWT auth (bcrypt), Resend managed email for OTP (signup + reset), Emergent object storage for logos/banners.

## User Personas
- **Admin (Harish Bhati):** full control of campaigns, categories, customers, wallet credits, withdrawals, dashboard.
- **Customer:** signup w/ email OTP, browse campaigns, referral links + share, wallet, withdrawals (KYC gated), statements, profile.

## Core Requirements (static)
- Strict role separation & data isolation (customers see only own data).
- Campaign CRUD with Live/Pause/Close + offer enable/disable; Delete = Archive (restorable).
- Wallet: admin manual credit; balance/earnings/withdrawn/pending computed from ledger.
- Withdrawal: KYC mandatory, min Rs.100, statuses pending/approved/paid/rejected.
- Statements: PDF/Excel/CSV.
- SEO slug campaign detail pages, search/filter, category & image management.

## Implemented (2026-06)
- ✅ Auth: register+email OTP verify, login (admin+customer), forgot/reset via OTP, JWT.
- ✅ Public site: Home (ticker+hero), About, Services, Contact, Campaigns list (search/filter), Campaign detail w/ referral link + WhatsApp/Telegram/Copy/native share.
- ✅ Admin: dashboard KPIs, campaign manager (full form, image upload, affiliate links, status/offer toggles, archive/restore), category CRUD, customers list + wallet credit modal, withdrawals approve/reject/paid.
- ✅ Customer: dashboard, campaigns, wallet + transactions, withdrawals (KYC gated), statements (PDF/Excel/CSV), profile + KYC/bank.
- ✅ Object storage image upload/serve; demo campaigns & categories seeded.
- ✅ Backend tested: 27/27 pass. Fixed wallet double-debit bug.

## Credentials
- Admin: bhatiharish276@gmail.com / Radhika@2023 (see /app/memory/test_credentials.md)

## Backlog (prioritized)
- **P1:** SMS OTP (DLT), automatic click/lead/conversion tracking, admin KYC verify/approve action, email statements/reports.
- **P2:** Multiple referral link management per customer, QR code on campaign detail, brute-force lockout on login, analytics charts.
- **P3:** Migrate startup event to FastAPI lifespan; split server.py into routers.

## Notes
- OTP emails send via Resend AND are logged to backend logs (`[OTP ...]`) for testing.
- Admin KYC approval currently: customer KYC submits as "pending" which already unlocks withdrawal; a formal admin verify toggle is backlog P1.


## Update (June 2026)
- Contact page: WhatsApp 'Chat on WhatsApp' button linked to wa.me/916376541191 with pre-filled message. Footer: WhatsApp + Social links set: Instagram https://www.instagram.com/growthwithharishbhati, Facebook https://www.facebook.com/share/1BadZkWMoV/, YouTube https://youtube.com/@radhikatradersofficial.
- Backlog: P1 Email OTP (signup/reset), P1 statement PDF/Excel/CSV download; P2 WhatsApp/SMS OTP, P2 automated click/lead tracking.

- About page: Owner & Founder Harish Bhati bio added — 7 years market experience (user explicitly said 7, not 6).
- Owner real photos added (/frontend/public/images/harish-bhati.jpeg, harish-bhati-2.jpeg) on About page (hero + avatar) and Contact owner card. Faces untouched; only camera watermark strip cropped.
- Avatar uses face-centered crop /images/harish-bhati-face.jpeg (user asked face clearly visible). Team photos: user will upload; add a "Radhika Traders Team" section (NOT on About page — put on Home or a separate Team section). No names/roles needed, just photos.
- Home page: "Radhika Traders Team" section with 4 real team photos (/images/team-1..4.jpeg), faces untouched, camera watermark cropped.
- Phone number clickable (tel:+916376541191) in Footer + Contact; Contact has "Call Now" button.
- Official logo added: /images/logo-mark.jpeg (RT monogram, used in Logo.jsx navbar/dashboard), /images/logo-full.jpeg (Footer + AuthShell left panel), favicon.png + title updated in index.html.
- Floating WhatsApp bubble (components/WhatsAppFloat.jsx) rendered globally in App.js, bottom-right, links to wa.me/916376541191.
- Statement download (PDF/Excel/CSV) verified end-to-end via UI + curl (Sep 2026).
- Email OTP (signup + forgot-password) verified: real OTP delivered to owner Gmail via Emergent email (Resend), Sep 2026. Note: example.com test addresses get 422 from email service; OTP still logged in backend logs for testing.
- Earnings Leaderboard: GET /api/leaderboard (current-month credit sums, customers only, names masked "First L."), shown on customer dashboard (components/Leaderboard.jsx) with my rank.
- Address updated (Sep 2026): "Bada Gawali Pura Rd, nearby Pitambara Hospital, Chhawani Naka, Chhawani, Agar, Madhya Pradesh 465441" in Footer + Contact (both open Google Maps). Home ticker (fake earnings notifications) intentionally KEPT per user for motivation.
- Go-live prep (Sep 2026): demo campaign seeding removed from server.py; all 8 demo campaigns + 10 test customers (+their txns/withdrawals/otps) deleted. Only admin remains. Categories seeding kept.
- Fixed N+1 in /admin/customers (batched txns/withdrawals). Deployment readiness check passed (Sep 2026).
- Affiliate redirect (Sep 2026): GET /api/go/{slug}?ref=CODE logs click in `clicks` collection and 302-redirects to campaign primary active affiliate URL (fallback: campaign page). Customer referral link on CampaignDetail now uses /api/go/. GET /api/my-clicks returns per-campaign click counts. Affiliate URLs auto-prefixed with https:// on save.
- Login bug on live: user connected custom domain radhikatraders.net; build baked that as API URL so opening via radhika-connect.emergent.host failed CORS. api.js now falls back to window.location.origin when env host != current host. Needs re-publish.
- Withdrawal payout details (Sep 2026): request snapshots payout_info (holder, A/C, IFSC, UPI, PAN) + user_mobile; customer form auto-fills UPI/A/C from KYC; admin Withdrawals shows "Pay to" card (components/PayoutDetails.jsx) with copy buttons + tel link.
- Payment proof (Sep 2026): PATCH /admin/withdrawals/{id} accepts proof_url + utr; on "paid" sends email (send_payment_email) with proof link to customer; customer Withdrawals shows UTR + "View payment proof". Admin uses MarkPaidDialog (upload screenshot + UTR).
- Offer banners: db.banners; GET /api/banners (enabled; all=true for admin), POST/PUT/DELETE /api/admin/banners. Admin page /admin/banners (AdminBanners.jsx). Customer dashboard shows OfferBanners carousel (auto-rotate 4.5s).
- Refer & Earn (Sep 2026): settings.referral_bonus (admin PUT /api/admin/settings, presets 0/10/20/50 on Admin Dashboard). Signup captures ?ref=CODE -> referred_by; on OTP verify referrer gets credit txn REF-xxxx if bonus>0. GET /api/my-referrals. Customer dashboard ReferEarnCard with /signup?ref=CODE link.
- Category tiles (CategoryTiles.jsx) on public Campaigns + customer Campaigns pages; categories seeded idempotently incl. Mutual Fund.
- Home hero: zero-investment messaging + green strip.
- Iteration 2 testing (Sep 2026): 37/37 backend tests pass + UI smoke pass for affiliate redirect, payout details, mark-paid proof, banners, refer&earn, category tiles, home zero-investment. All NEED RE-PUBLISH to reach live radhikatraders.net.
- Login separation (Sep 2026): /api/auth/login takes portal ("customer"|"admin"); admin accounts rejected (403) on customer /login, customers rejected on /admin/login. Tests updated to pass portal=admin.
- UPI QR (Sep 2026): KYC has upi_qr_url (customer uploads via /api/upload — now allowed for customers, images only); stored in bank.upi_qr_url, snapshotted into withdrawal payout_info; admin PayoutDetails shows QR thumbnail (wd-qr-<id>).
- Iteration 3 final pre-publish regression (Sep 2026): 45/45 backend tests pass, all UI flows + 8 public pages clean. Cleared for Re-publish.
- PHASE 1 (Sep 2026): campaigns public list = live only; /api/go non-live -> /offer-ended?c=slug&s=status; OfferEnded page; CampaignDetail inactive notice. Notifications: db.notifications per-user, GET /api/notifications, POST /api/notifications/read; NotificationBell in DashboardLayout (customer). Campaign set live -> announce_campaign_live (in-app + email to all verified customers, logged in db.broadcasts). Admin KYC mgmt: GET /api/admin/kyc, PATCH /api/admin/kyc/{uid} (pending/verified/rejected/deactivated) + AdminKyc page; withdrawals now require kyc verified. Admin Broadcast page: POST /api/admin/broadcast (email+in_app, all/selected, campaign attach), GET /api/admin/broadcasts. Payout email redesigned per spec. Logout fix: 401 interceptor + rt:logout event, logout -> /login replace. WhatsApp bubble icon-only, hidden on auth pages. Home hero agency positioning + 8 service tiles + CTAs Explore Services/Partner With Us; Partners page /partners; Services page rewritten; nav Partners; footer Our Team (#team). ContactLinks (tel/mailto) in Customers + KYC.
- WhatsApp/SMS API: user chose EMAIL instead (paid APIs declined). Phase 2 pending: Leads system, transaction password, forgot-email.
- LEADS (Sep 2026): campaign.lead_fields (10 fields name/mobile/email/pan/dob/aadhaar/bank_account/ifsc/upi/address, each enabled+required; configured in CampaignForm). /api/go -> /join/{slug}?ref if any field enabled. GET /api/join/{slug}, POST /api/leads/{slug} -> db.leads (lead_id LD-xxxx, partner, status pending/approved/rejected, account_status pending/account_opened/rejected). Admin: GET /api/admin/leads (filters campaign_id,status,account_status,ref,search,date_from,date_to), /admin/leads/summary, PATCH /admin/leads/{id}. Customer: GET /api/my-leads, page /my-leads. Pages: LeadForm.jsx (/join/:slug), AdminLeads.jsx (/admin/leads), MyLeads.jsx. Partner notified in-app on new lead / status change.
- Campaign types expanded (First Trade, Trade, Non-Trade, Turnover, SIP, Lump Sum, Account Opening, Fund Add, KYC Complete, Card Activation, Loan Disbursal, Policy Issued, App Install, Lead/Form Fill). Refer&Earn card lists joined people (full name, date, KYC status) via /api/my-referrals recent[50].
- Iteration 4 testing: 59/59 backend + full UI pass for Phase 1+2 (status sync, notifications, KYC mgmt, broadcast, leads, logout, whatsapp, home/partners/services).
- Home hero visual: replaced owner photo with stock finance/marketing collage (/images/hero-team.jpg (team working), hero-wfh.jpg (woman working from home on laptop, top view); hero-money/hero-marketing kept as spares) per user request; owner photo stays on About page.
- PHASE 3 (Sep 2026): KYC auto-verifies on submit (PAN/IFSC/acct/aadhaar/UPI format validation + duplicate PAN check); admin can still reject/deactivate. Transaction password (4-6 digit PIN, bcrypt): POST /api/security/transaction-password (set via login password; reset via email OTP purpose txn from /security/transaction-password/otp), 5 wrong attempts -> 30 min lock; required on POST /api/withdrawals (transaction_password). POST /api/security/change-password. GET /api/security/status (has_txn_password + last 10 security_logs). Forgot email: POST /api/auth/recover-email {mobile, pan|dob} -> masked email, 5/hour rate limit, logged. Profile has dob field + Security section (SecuritySettings.jsx); /forgot-email page; Login has Forgot Email link.
- Live sync (Sep 2026): lib/useLivePoll.js polls every 10s + on tab focus; used in CustomerCampaigns, CustomerDashboard, public Campaigns, CampaignDetail. NotificationBell polls 15s. Admin status changes reflect on customer panel without refresh.
- Iteration 5: 67/67 backend tests + UI pass for Phase 3 (KYC auto-verify, txn PIN, change password, forgot email).

## 2026-06 — Deployment readiness check (pre-republish)
- deployment_agent: PASS (no blockers). Only perf warnings.
- Fixed: /api/admin/customers wallet totals now computed via Mongo aggregation ($group/$sum) instead of loading up to 100k txns/withdrawals in memory. Verified values match /api/wallet.
- Remaining perf backlog (P2): pagination/projection for /admin/leads, /leads, /campaigns list.

## 2026-06 — Login brute-force lockout
- POST /api/auth/login: per ip:email counter in db.login_attempts (unique index on identifier). 5 failed -> 429, locked 30 min. Correct password rejected while locked. Counter cleared on success / after lock expiry. security_logs event "login_locked". Verified via curl (401x4 with attempts-left msg -> 429 -> unlock -> 200).

## 2026-06 — Join/Apply fix + My Leads details
- CampaignDetail "Join / Apply Now" now routes via /api/go/{slug}?ref= (was direct partner URL, bypassing lead form + offer-stop check). Disabled grey button when paused/closed.
- GET /my-leads returns `details` [{key,label,value}] with all form fields (labels from campaign lead_fields); MyLeads.jsx shows them per lead, mobile is tel: link.
- Verified: paused -> /api/go 302 to /offer-ended, /api/join 404; live -> /join form. UI screenshot OK.

## 2026-06 — Admin Security page
- New /admin/security (nav: "Security / Password") using SecuritySettings showTxn={false}. Admin can change login password.
- Startup seed no longer overwrites existing admin password_hash with ADMIN_PASSWORD env (only creates admin if missing; ensures role=admin). Verified: change pw -> restart -> new pw persists.
- Admin forgot-password works via /admin/login -> Forgot Password (email OTP).

## 2026-06 — PWA support
- public/manifest.json (standalone, theme #B91C1C, shortcuts), public/sw.js (network-first navigation, cache-first hashed static/images, skips /api), icons in public/icons/ (192/512/maskable/apple-touch) generated from logo-mark.jpeg.
- index.html: manifest link + apple meta tags. index.js registers /sw.js. InstallPrompt.jsx (global in App.js): beforeinstallprompt banner (Android/Chrome), iOS Share->Add to Home Screen hint, dismiss remembered 7 days, hidden when already standalone.
- Verified: SW registered+controlling, manifest served, banner renders (data-testid pwa-install-banner).

## 2026-06 — Campaign highlight chip
- components/CampaignChip.jsx: colored pill (color hashed from campaign name, consistent per campaign) with megaphone icon. Used in customer MyLeads (my-lead-campaign-{id}), admin AdminLeads table (lead-campaign-{id}) and lead detail modal.

## 2026-06 — Lead search
- Customer MyLeads: client-side search (name/mobile/email/lead id/campaign/any form field; whitespace-insensitive) + campaign & status dropdowns + result count + no-match state. testids: my-leads-search, my-leads-filter-campaign, my-leads-filter-status, my-leads-result-count, my-leads-no-match.
- Admin /admin/leads search now also matches ref_code and data.pan.

## 2026-06 — Offer banners: 2s auto-slide + campaign link
- BannerIn.campaign_id; GET /banners enriches campaign_slug/campaign_name/campaign_live (also derives from legacy link "/campaign/{slug}").
- OfferBanners.jsx: slides every 2000ms with translateX transition, pause on hover, dot nav. Campaign banners link to /api/go/{slug}?ref={referral_code} (new tab) -> lead form -> partner site. testids: offer-banner-link/title/image.
- AdminBanners: campaign dropdown (banner-campaign); custom link disabled when campaign chosen.
- Preview test banners created (Choice Trade -> choice-trade-test, All Campaigns -> /campaigns).

## 2026-06 — Install prompt UX
- Compact single-row bar; mobile bottom (inset-x-2 bottom-2), desktop bottom-LEFT (no overlap with WhatsApp float). Adds body padding-bottom 96px while visible so nothing is hidden behind it. Auto-hides after 20s (no dismiss stored); X = 7-day dismiss. Deferred prompt stored on window.__rtInstallPrompt; "Install App" button in DashboardLayout sidebar (sidebar-install-app) when available and not standalone.

## 2026-06 — Admin-controlled minimum withdrawal
- settings.app.min_withdrawal (fallback env MIN_WITHDRAWAL=100). GET /settings/public returns it; PUT /admin/settings accepts partial {min_withdrawal} or {referral_bonus} (>=1 validation). POST /withdrawals enforces dynamic minimum.
- Admin Dashboard: MinWithdrawalSetting.jsx (presets 100-500 + custom; testids min-withdrawal-preset-{n}, min-withdrawal-custom, min-withdrawal-save, min-withdrawal-current). Customer Withdrawals shows live min (withdraw-min) and input min.

## 2026-06 — Signup bonus with locked Bonus Wallet
- settings.signup_bonus (default 50; admin PUT /admin/settings {signup_bonus}, 0 = OFF; AdminDashboard SignupBonusSetting presets 0/10/20/50/100/200 + custom).
- On verified signup via referral (pay_referral_bonus): txn {type:"bonus", status:"locked"} for NEW user + notification. compute_wallet returns bonus_locked (excluded from balance). Referrer bonus unchanged.
- unlock_signup_bonus(partner_id) called in PATCH /admin/leads when status=approved or account_status=account_opened -> bonus txns become type credit/completed + notification.
- UI: Signup page banner (signup-bonus-banner) when ref present; ReferEarnCard share message mentions signup bonus (refer-signup-bonus-note); Wallet page Bonus Wallet card (bonus-wallet-card, wallet-bonus-locked) + LOCKED tag on txns; Dashboard strip (dash-bonus-locked).
- Verified e2e via API: set 75 -> signup -> bonus_locked 75 -> lead approved -> balance 75.

## 2026-06 — Admin withdrawal ON/OFF switch
- settings.withdrawals_enabled (default true) + withdrawals_paused_message. PUT /admin/settings partial. POST /withdrawals -> 403 with message when paused (checked before KYC/PIN).
- AdminDashboard: WithdrawalToggleSetting.jsx (withdrawal-toggle-btn, withdrawal-toggle-current, withdrawal-paused-message[-save]). Customer Withdrawals page hides form and shows withdraw-paused-notice when paused.

## 2026-06 — Referral limits + Withdrawal schedule
- settings.referral_daily_limit (2) / referral_monthly_limit (10), 0=unlimited. Enforced in POST /auth/register (counts verified users with referred_by_code in IST day/month window; invalid code -> 400). GET /my-referrals returns today/month/limits. Admin ReferralLimitSetting.jsx (referral-daily-*, referral-monthly-*). ReferEarnCard shows usage chips (refer-limits).
- settings.withdrawal_days [0-6, 0=Sun] / withdrawal_dates [1-31]; empty = no restriction. withdrawals_open(s) -> (open, reason) using IST; /settings/public + PUT /admin/settings return withdrawals_open & withdrawals_closed_reason; POST /withdrawals 403 with reason. WithdrawalToggleSetting.jsx: master switch + weekday/date chips + Save schedule (withdrawal-day-{i}, withdrawal-date-{d}, withdrawal-schedule-save). Customer page uses withdrawals_open.

## 2026-06 — Email deliverability (Primary tab)
- email_service.py: removed promo signals (emoji subjects, "Good News/Grab", colored hero blocks, big buttons). Plain personal layout, personal sign-off (Harish Bhati), OTP subject "<code> is your Radhika Traders verification code". EMAIL_FROM_NAME="Harish Bhati - Radhika Traders". Test send -> 202.

## 2026-06 — Professional invite/share messages + promo email deliverability
- ReferEarnCard: inviteMessage (name, agency intro, zero investment, dynamic signup bonus line from settings, link, tagline); preview box (refer-message-preview) + "Copy message" (refer-copy-message); link-only copy (refer-copy). ShareButtons accepts copyText. CampaignDetail copy/share also sends professional applyMessage.
- Campaign-live/broadcast emails: plain personal style, first-name subject, per-user personal referral link (/api/go/{slug}?ref=), reply invitation, no boxes/buttons/emoji. Test broadcast -> 202.

## 2026-06 — Light-branded emails
- _wrap: red-left-border brand header "RADHIKA TRADERS / TRUSTED PARTNER FOR FINANCIAL GROWTH" (text only, no image). _campaign_block: amber-left-border card with payout/company/fund/requirement rows + small red "Open my referral link" button + plain link. _signature: Harish Bhati / Founder + WhatsApp +91 63765 41191 + www.radhikatraders.net. _first() capitalizes. Real test sent to harishbhati4581@gmail.com (202).

## 2026-06 — Branded email v3 (user confirmed Primary delivery)
- _wrap: solid red header band (RADHIKA TRADERS + tagline, amber underline), dark footer (address, WhatsApp, site). From name back to "Radhika Traders"; signature "Team Radhika Traders / Harish Bhati, Founder".

## 2026-06 — Welcome letter
- email_service.welcome_letter_paragraphs() + send_welcome_email(). verify-otp (signup) stores user.welcome {issued_at, signup_bonus} and background-sends welcome email (customers only). GET /me/welcome-letter (dynamic, works for old users), POST /me/welcome-letter/resend.
- Frontend: /welcome-letter page (WelcomeLetter.jsx: branded letter, Partner ID, date, print/save PDF, email copy; testids welcome-letter, welcome-ref-code, welcome-print, welcome-resend). Profile page card link (profile-welcome-letter).
- Real welcome email sent to harishbhati4581@gmail.com (id d02d0712...).
- Customer sidebar: added "Welcome Letter" nav item (/welcome-letter) between Statements and Profile.

## 2026-06 — Account controls, duplicate block, password eye, OTP robustness
- users.account_status: active|deactivated(Paused)|disabled|deleted (+reason, history). PATCH /admin/customers/{uid}/status {status, reason} (reason required unless active; "purge" = hard delete user+txns+withdrawals+notifications). Login + get_current_user block deactivated/disabled (403 message) and deleted (401). Referral links/leads ignore disabled/deleted partners. /admin/customers?include_deleted=true; default hides deleted and unverified. AccountStatusControl.jsx in AdminCustomers (acct-{status}-{id}, acct-reason, acct-confirm, customer-status-{id}, customer-show-deleted).
- Register: mobile normalized to 10 digits; duplicate verified mobile or email (incl. deleted) -> 400. Profile mobile update also checked.
- PasswordInput.jsx (eye toggle) replaces all type=password inputs (Login, AdminLogin, Signup, ForgotPassword, SecuritySettings, Withdrawals PIN). testid `${id}-toggle`.
- OTP: send_email retries on 429/5xx (3x). register/resend-otp return 502 with message if email fails; register removes the unverified doc it just created. Signup resend shows server detail. Admin customers/dashboard/KYC exclude unverified users.
- Test credentials: bhatiharish276@gmail.com / Radhika@2023 (admin, portal=admin), testcust@example.com / Test@1234 (PIN 5678).
- iteration_6/7 testing: all pass (signup OTP, dup block, unverified hidden, password toggles, account controls full flow). NOTE: email provider returned 429 during heavy QA sends — likely cause of user-reported live OTP failures; register now surfaces 502 error instead of false "OTP sent".

## 2026-06 — KYC confirm account + welcome modal
- Profile KYC: Confirm Account Number field (kyc-account-confirm; paste disabled) with live match/mismatch text (kyc-account-match / kyc-account-mismatch); submit blocked on mismatch. Backend KycIn.bank_account_confirm optional -> 400 if differs.
- WelcomeModal.jsx on CustomerDashboard: shows once after signup (sessionStorage rt_just_signed_up set in Signup verify step; localStorage rt_welcome_seen_{id}). Branded header, Partner ID, 3 steps, CTA to KYC / welcome letter. testids welcome-modal, welcome-modal-code, welcome-modal-kyc, welcome-modal-letter, welcome-modal-close.
- iteration_8: KYC confirm + welcome modal all pass (3 pytest + 17 UI assertions).

## 2026-06 — Banner display fix
- OfferBanners + AdminBanners: image container aspect-[3/1] with object-contain on dark bg (was fixed h-44/h-56 + object-cover which cropped top/bottom of 1200x400 uploads). Full image always visible.

## 2026-06 — Auto campaign banners in slider
- GET /banners (customer view) appends auto entries for every live+offer_enabled campaign with banner_url and show_in_slider!=False (id "auto-<cid>", auto:true, subtitle "Earn ₹X per approved account", links via campaign_slug). Manual banner for same campaign_id takes precedence. CampaignIn.show_in_slider (default true) + checkbox in CampaignForm (cf-show-in-slider). AdminBanners shows info note (banners-auto-note).

## 2026-06 — PAN/Aadhaar validation + Lead export
- lib/validators.js (formatPan uppercase+alnum max10, formatAadhaar digits max12, panError/aadhaarError). Applied in LeadForm (lead-pan-error / lead-aadhaar-error) and Profile KYC (kyc-pan-error / kyc-aadhaar-error); submit blocked on error. Backend: /leads uppercases PAN, validates PAN + 12-digit Aadhaar; /profile/kyc Aadhaar msg.
- GET /admin/leads/export?format=xlsx|csv&date_from&date_to&campaign_id&status&account_status&ref&search -> file (columns: Lead ID, Date, Time, Campaign, statuses, partner, ref, all lead field labels, reject reason, updated). AdminLeads: date presets (lead-preset-today/yesterday/last7/this_month/last_month/custom/all) + custom From/To + LeadExport buttons (lead-export-xlsx / lead-export-csv). Verified xlsx (10 rows) + csv via curl.

## 2026-06 — Reports (admin -> publishers, 7-day expiry)
- db.reports {title, note, file_path, file_name, content_type, size, audience all|selected, recipients[], created_at, expires_at(+7d), downloaded_by[]}. POST /admin/reports (multipart: file, title, note, audience, user_ids csv, send_email) -> stores via put_object under {APP}/reports/, notifications + background send_report_email (link /reports). GET/DELETE /admin/reports. GET /reports (customer, access by audience/recipients, unexpired), GET /reports/{id}/download (marks downloaded_by). _purge_expired_reports() runs on list calls + startup; marks db.files is_deleted. Max 25MB.
- UI: /admin/reports (AdminReports.jsx: report-title, report-file, report-note, report-audience-all/selected, report-recipient-{id}, report-send-email, report-send, report-row-{id}, report-delete-{id}); /reports (Reports.jsx: report-item-{id}, report-download-{id}, report-days-{id}). Nav: admin "Send Reports", customer "Reports & Files".
- iteration_10 (PAN/Aadhaar + export) and iteration_11 (Reports feature): all pass (15 pytest + UI).

## 2026-06 — Campaign live: auto banner + one-time email; report delete cleanup
- POST /api/campaigns with status=live now announces (in-app + email) once; `live_announced_at` flag guards re-sends (pause→live never re-emails).
- GET /api/banners auto-includes live campaigns even without banner_url; OfferBanners.jsx renders generated slide (offer-banner-generated) using logo/company.
- DELETE /api/admin/reports/{id} also removes customers' report notifications (notifications now store report_id).
- Campaign-live email made personal (plain link, no button, throttled 0.6s) for Primary-tab deliverability.
- iteration_12: all pass (6 pytest + UI).

## 2026-06 — Final dev batch: copy, dates, wallet, KYC/profile edit, speed
- Per-field copy (CopyValue.jsx) on admin leads rows/modal, customer My Leads, admin KYC list/modal (PAN/A-C/IFSC/UPI). One value per click.
- Admin Leads "Custom Range" chip opens inline From/To panel (lead-custom-range) — filters instantly; presets untouched.
- Lead "Add Fund" (POST /api/admin/leads/{id}/fund) credits referring publisher; fund_history/fund_total on lead; separate from approval.
- Wallet Adjust (POST /api/admin/wallet/adjust add/deduct/zero, reason required, confirm step) → wallet_adjustments log + txn + notification.
- Admin edit customer profile/KYC (PUT /api/admin/customers/{id}/profile|kyc, GET .../detail with profile_history/kyc_history). Customer edits log by='self'.
- Strict IFSC (11 chars, 4 letters+0+6) + UPI format validation on customer Profile and admin edit dialog (backend already strict).
- Speed: React.lazy route splitting, /go parallel lookups + background click log, LeadForm redirect 900ms.
- iteration_13: 17 pytest + all UI flows pass.

## 2026-06 — Share Kit, emoji messages, auto campaign banners v2
- Share Kit (ShareKit.jsx) on campaign detail for customers: 1080x1080 poster (share_kit.py, PIL + qrcode, bundled Liberation fonts in backend/assets), QR (GET /api/share/qr), poster (GET /api/share/poster/{slug}), 3 WhatsApp captions (Hindi/English/Short). Refer & Earn card shows invite QR.
- Invite + campaign apply messages: emojis, WhatsApp *bold*, Title-cased partner name.
- Auto banners v2: /api/banners auto entries carry type/payout/investment/requirement/benefit/company; GeneratedSlide with LIVE badge when no image; admin GET /api/banners?all=true → {manual, auto}; PATCH /api/admin/campaigns/{id}/slider (show_in_slider, slider_order, banner_headline, banner_tagline); AdminBanners "Automatic campaign banners" section (hide/reorder/edit headline, link to campaign edit via /admin/campaigns?edit=id). Slider aspect 16/9 mobile, 3/1 desktop.
- iteration_14 (share kit/IFSC/copy) + iteration_15 (auto banners): pass.

## 2026-06 — IFSC bank lookup
- GET /api/ifsc/{code} (auth) → Razorpay public IFSC API (all RBI banks incl. RRB/Payments/SFB/co-op), Mongo cache `ifsc_cache` (30d, ISO strings), non-blocking. IfscBankInfo.jsx shows bank/branch under IFSC on customer Profile + admin edit dialog; bank_name/branch stored in users.bank on KYC save; shown in Admin KYC list/modal.

## 2026-06 — Login/redirect speed
- Login: parallel DB lookups, bcrypt verify in thread, bcrypt rounds 12→10 with transparent rehash on successful login (auth_utils.needs_rehash). ~370ms→~190ms; 10 concurrent logins 2.7s→1.06s.
- Added Mongo indexes (users.referral_code/mobile, leads.*, transactions/withdrawals/notifications/clicks user_id, etc.).

## 2026-06 — Bank name in payouts
- Withdrawal payout_info now stores bank_name/branch at request time; GET /api/admin/withdrawals backfills older rows from IFSC lookup cache (persisted). PayoutDetails.jsx shows "Verified from IFSC" bank chip (wd-bank-{id}) for bank transfers and bank name in Alt A/C line for UPI payouts.

## 2026-06 — Website Shutdown Switch (maintenance mode)
- settings.app: shutdown_enabled/message/reopen_at/by/at. shutdown_state() auto-reopens when reopen_at passes. GET /api/status/public; GET/PUT /api/admin/shutdown (admin password required, security log).
- When active: customer get_current_user → 503 {code:shutdown}, customer login → 503, register/lead POST → 503, /api/go → /maintenance. Admin untouched.
- Frontend: ShutdownGate (polls 45s, listens rt:shutdown → logs customer out) renders MaintenancePage (message, reopen time IST + countdown, WhatsApp, admin link) for all non-/admin routes; /maintenance route. ShutdownControl on Admin Security page (message, reopen datetime, confirm + password).

## 2026-06 — Bugfix: Add Fund dialog hidden
- LeadFundDialog opened at z-50 behind lead detail modal (z-[70]) → looked dead on production. DialogContent now accepts overlayClassName; fund dialog uses z-[90]/overlay z-[80]. Verified via real click.

## 2026-06 — Deployment health check
- Fixed: .gitignore no longer ignores .env; removed _purge_expired_reports() from startup (runs lazily on report listing). Deployment agent: PASS.

## 2026-06 — Withdrawal celebration
- Celebration.jsx: canvas flower/confetti burst (4.2s, z-200, pointer-events none) + WebAudio chime; CelebrationLayer mounted in App.js; `celebrate(key)` once-per-key via localStorage.
- Triggers: customer submits withdrawal (congrats toast + burst); customer's withdrawal transitions to approved/paid (useWithdrawalCelebration, no retroactive fire); admin marks approved/paid. Nothing else triggers it.

## 2026-06 — KYC Search
- GET /api/admin/kyc/search?q= (admin only; 403 for customers; min 3 chars) matches PAN/Aadhaar/Client(referral) ID/Customer ID/mobile/email/name/account/UPI. Returns kyc status incl. not_submitted.
- AdminKyc: dedicated search box (paste OK, Enter/Search/Reset), status chips Pending/Approved/Rejected/Deactivated/"KYC not submitted", "Not Found" state; results reuse existing rows + actions.

## 2026-06 — Admin email alert on new withdrawal
- POST /api/withdrawals → BackgroundTask _notify_admin_withdrawal: email (send_admin_withdrawal_alert: customer, Client ID, amount, IST date/time, method, status Pending, "Open & review" link → /admin/withdrawals?highlight=<id>) to all admin users + ADMIN_EMAIL, plus admin bell notification.
- AdminWithdrawals reads ?highlight= → scrolls to and outlines that request ("From email alert").

## 2026-06 — Admin Leads filter: closed/archived campaigns
- Campaign dropdown now lists live + paused/closed (status label) + archived campaigns (via /campaigns/archived) so old leads stay filterable; labels "All campaigns (incl. closed/archived)", "All lead statuses", "All account statuses". Leads are never deleted with campaigns (soft-archive only).

## 2026-06 — Dedicated Customer Referral (admin-only, separate from standard referral)
- Collections: dedicated_referrals {user_id, payout, enabled, eligible_count, total_earned}, dedicated_referral_log (admin changes + referral_paid events).
- pay_dedicated_referral(new_user) called right after pay_referral_bonus on OTP verify; pays extra payout only if referrer enabled; once per referred user (dedicated_referral_paid flag); txn source dedicated_referral. Standard referral code untouched.
- API (admin): GET /admin/dedicated-referrals, GET .../search?q=, POST, PATCH /{uid}, GET /{uid}/log. Page /admin/dedicated-referrals (nav "Dedicated Referral"): search by name/Customer ID/mobile, quick payouts ₹5/10/15/20 + custom, enable/disable, edit payout, stats, activity log modal.
- NOTE: routes must be defined BEFORE app.include_router(api) (block placed above it).

## 2026-06 — Speed pass 2 (perceived UI lag)
- AuthContext caches user in localStorage (rt_user) → ProtectedRoute renders instantly on reload, /auth/me revalidates in background (only 401/403 clears session).
- ChunkPrefetcher in App.js warms all route chunks on idle after login (role-based) → menu clicks ~100–220ms.
- Polling reduced: useLivePoll default 10s→20s, NotificationBell 15s→30s (visible tab only).
- Measured (dev preview): login→dashboard ~1.0s, page clicks 106–220ms, reload→content ~0.8s. Backend APIs ~100–150ms (network floor).

## 2026-06 — Employee Management System (RBAC + immutable activity logs)
- Employees stored in `users` with role="employee", unique `username` (partial unique index), synthetic email `<username>@employee.radhikatraders.net`, bcrypt password, `permissions` {leads, withdrawals, campaigns, reports, clients, payments: none|view|edit}, account_status active|disabled|deleted (soft delete frees username), employee_code EMP-xxxx.
- `rbac.py`: `require_perm(module, level)` dependency (admin = all; employee = per permission; else 403) + `log_activity()` → append-only `activity_logs` {actor_id/name/role/username, action, entity_type/id/label, campaign_id/name, client_id/name, status, amount, detail, ip, created_at}. NO edit/delete endpoints for logs.
- `employee_routes.py`: POST /api/auth/employee/login (username+password, 5 fails → 429 lock 30m, disabled → 403), POST /api/employee/change-password, GET /api/employee/my-activity; super admin: GET/POST /api/admin/employees, PATCH /{id} (name/mobile/permissions/status/password), DELETE /{id}; GET /api/admin/activity-logs (filters employee_id, action, campaign_id, entity, status, date_from/to IST, role) + /meta.
- server.py: module routes switched from require_admin → require_perm (leads/withdrawals/campaigns+banners+categories/reports+broadcast/clients=customers+KYC/payments=credit+adjust+lead fund). Admin-only kept: dashboard, settings, shutdown, notifications, dedicated referrals, employees, logs. Activity logging added to all these mutating routes + leads export. /auth/login rejects employees (403 → use employee login).
- Frontend: /employee/login (EmployeeLogin.jsx), /employee workspace (EmployeeDashboard.jsx: permitted module tiles, change password, my activity), /admin/employees (AdminEmployees.jsx: create/edit/perm matrix/disable/reset pw/delete), /admin/activity-logs (AdminActivityLogs.jsx: filters + table). nav.js items carry `perm`/`adminOnly`; DashboardLayout filters sidebar per user and shows view-only-banner; ProtectedRoute role="admin" + perm allows employees; lib/perm.js useCan(). AdminWithdrawals/AdminLeads hide action buttons without edit permission (server enforces anyway). ShutdownGate treats /employee as admin area.
- iteration_18: 43/43 backend + all UI flows pass. Test employee: rahul.k / Emp@1234.

## 2026-06 — Dedicated Referral: all customers listed
- GET /admin/dedicated-referrals/search now accepts empty q → returns ALL verified, non-disabled customers (name-sorted, up to 1000) with kyc_status; non-empty q filters server-side.
- AdminDedicatedReferrals.jsx: loads full customer list on page open (ded-customer-count "x / y customers"), live client-side filter (name/ID/mobile/email), per-row "Add" button (ded-select-{uid}) → inline payout picker → enable. Already-added rows show badge.

## 2026-06 — Dedicated payout visible to customer
- GET /my-referrals now returns `dedicated: {enabled, payout, eligible_count, total_earned, since}` (null if not enabled).
- ReferEarnCard.jsx: dark "Dedicated Referral Partner · Active" banner (refer-dedicated-banner) with ₹payout, paid-referral count and dedicated earnings; headline shows combined total (₹bonus + ₹dedicated); "earned" pill includes dedicated earnings.

## 2026-06 — First-load speed pass
- index.html: Google Fonts moved from CSS @import (render-blocking) to non-blocking preload→stylesheet; unused Inter removed; weights trimmed; emergent script `defer`; inline CSS spinner shown while JS loads; system font fallbacks.
- App.js: Login / LeadForm / OfferEnded / CustomerDashboard now lazy (main bundle 548KB → 410KB); likely-next chunk prefetched immediately based on URL / stored token.
- Images recompressed & resized (logo-full 129→28KB, logo-mark 70→18KB, hero/team ~45% smaller); hero img fetchpriority=high, below-fold imgs loading=lazy. SW cache bumped to rt-pwa-v2.
- Cold-load pass 2: removed unused @tanstack/react-query provider from index.js (main 410→381KB); PWA service worker now registers on idle after load; PostHog analytics init deferred to idle after load (no longer competes with first paint). Cold home load ~0.9s on preview.

## 2026-06 — Admin Wallet Balances + Customer Statement
- GET /api/admin/wallets?show=holding|all (perm payments:view): per-customer balance, pending withdrawal, total due, earned/paid, bank/UPI, KYC, last credit/paid; summary totals (liability). Aggregation-based (no per-user loop).
- GET /api/admin/customers/{uid}/statement (JSON ledger w/ running balance + withdrawals) and /statement/download?format=pdf|excel|csv (shared `_statement_file`, PDF header now includes mobile/ID/withdrawn/pending).
- Frontend: /admin/wallets (AdminWallets.jsx: stats, search, show/sort, CSV export, Statement button) + CustomerStatementDialog.jsx (used in Wallet Balances and Customers page "Statement" button). Nav item "Wallet Balances" (perm payments).

## 2026-06 — Dark / Light mode (panels)
- lib/theme.js (localStorage rt_theme, toggles <html class="dark">, theme-color meta). ThemeToggle in DashboardLayout header (desktop: theme-toggle, mobile: theme-toggle-mobile); dark class applied only while a DashboardLayout page is mounted (customer/admin/employee panels), public site stays light.
- index.css: `.dark` overrides for the common Tailwind utilities (bg-white/slate, text-slate-*, borders, tinted badges, inputs, gradients) + shadcn dark tokens.

## 2026-06 — Strict Aadhaar + IFSC validation
- Backend `aadhaar_error()` (12 digits, cannot start 0/1, not all-same, Verhoeff checksum) used in _validate_kyc (customer + admin KYC edits) and lead form dynamic `aadhaar` field.
- IFSC now verified against Razorpay IFSC list in `_apply_kyc` and lead-form `ifsc` field: invalid_format/not_found → 400 rejected; lookup_unavailable (network) → allowed.
- Frontend validators.js aadhaarError has Verhoeff; IfscBankInfo shows red "Invalid IFSC" for not_found.

## 2026-06 — Campaign-wise duplicate leads + Account workflow
- create_lead normalizes name/mobile(+91/0 stripped → 10 digits)/email/PAN; stores `dup_keys` {pan,mobile,email,dob,name}. `find_duplicate_lead(campaign_id, keys)`: candidates in SAME campaign matching any strong key (pan/mobile/email); duplicate if ≥1 strong + ≥2 total fields match. Lead saved with status="duplicate", duplicate_of (lead_id), duplicate_of_id, duplicate_fields, duplicate_reason "Duplicate Match: PAN + Mobile + Email". Same person in another campaign = normal lead. No global uniqueness.
- Submission never blocked: response still returns redirect_url (+ `duplicate` flag). Double-click/simultaneous: unique partial index on `submit_key` (campaign:hash(keys):minute) → returns existing lead.
- Admin PATCH: status change on duplicate lead → 400 (system-controlled); account_status now pending(Not Started)|account_opened|trade_done|rejected; "Account Open" no longer auto-approves lead. Summary adds duplicate & trade_done; export adds Duplicate Of/Reason. Startup backfills dup_keys for old leads + indexes.
- UI: AdminLeads (Duplicate summary card, filters, violet badge, duplicate info box with original lead + matched fields, Approve/Reject hidden for duplicates, buttons Account Open / Trade Done / Not Started / Account Rejected); MyLeads (Duplicate + Trade Done counts/filters, duplicate notice with original lead).
- PAN validation strengthened (frontend panError + backend pan_error): format, 4th letter must be a valid PAN type (ABCFGHLJPT), rejects AAAAA…/0000 patterns. Lead form now also validates IFSC (format + live bank lookup box, red "Invalid IFSC"); admin-lead status dropdown merged: Pending/Approved/Rejected/Duplicate/Account Open/Trade Done.
- Duplicate leads now also get account_status="rejected" + reject_reason; ANY status/account change on a duplicate lead → 400 (locked); admin UI hides all action buttons for duplicates. Double-click idempotency window narrowed to 5s bucket (submit_key), so a genuine re-submission after a few seconds is recorded as a Duplicate lead.
- Duplicate rule relaxed per user: ANY single strong field match (mobile / PAN / email / Aadhaar) in the same campaign = duplicate; name only counts together with DOB. Originals exclude leads already marked duplicate.
- POST /api/admin/leads/rescan-duplicates (super admin; ?include_approved=false default) re-checks all existing leads oldest-first per campaign and marks later repeats duplicate+rejected (stores previous_status, duplicate_marked_by=rescan). Button "Re-scan old leads for duplicates" on Admin Leads (admin only).
- Re-scan now includes Approved leads by default (include_approved=True): later approved repeats in the same campaign become duplicate+rejected (previous_status kept); the oldest lead per person per campaign stays as original. Wallet credits are NOT reversed automatically.
- Referral payout fix: pay_referral_bonus skips the standard referral credit when the referrer has an ENABLED dedicated referral (dedicated payout replaces it; never both). Dedicated OFF → standard bonus. New-user signup bonus unaffected. ReferEarnCard wording updated ("replaces the standard bonus"). Sim: /app/backend/tests/sim_single_referral_payout.py
- Double referral payout cleanup tool: GET /api/admin/wallets/double-payouts (scan REF+DREF pairs for same referrer+joiner within 1h; marks already reversed via `reverses` field) and POST .../reverse (debits only available balance — pending withdrawals never touched; partial/skipped reported; logs activity + wallet_adjustments). UI: Wallet Balances → "Scan extra / double payouts" (DoublePayoutDialog.jsx, admin only).
- Admin Dashboard "Money owed to customers" section: (1) Lying in wallets (not yet requested), (2) Withdrawal requested (to be paid) with request count, (3) Total payable + paid-out so far; link to Wallet Balances. Backend /admin/dashboard now reuses `wallet_rows()` (same math as Wallet Balances page, existing customers only) and filters withdrawals to existing customers.

## 2026-06 — Signup Bonus (custom, server-side)
- Settings: `signup_bonus_enabled` (ON/OFF) + `signup_bonus` amount (admin PUT /admin/settings). /settings/public returns signup_bonus=0 when OFF so all customer-facing text adapts.
- Old flow (locked "bonus" txn at signup, only for referred users) REMOVED. New: `grant_signup_bonus(user_id, lead)` runs only when admin sets a lead status=approved (not on Account Open): feature ON, amount>0, customer, not already paid (user flag + txn check incl. legacy SB-/bonus), duplicate-identity check vs EARLIER customer accounts (same mobile/email/PAN → not_eligible, logged once), then credit txn "Signup Bonus" (ref SB-, source signup_bonus, unique partial index on signup_bonus_for). Works with or without referral link. Legacy locked bonuses still unlock via unlock_signup_bonus.
- db.signup_bonus_log: user name/ID/mobile, amount, lead, approval_status, status credited|not_eligible, wallet_credit_status, reason, referred flag. GET /admin/signup-bonus/log (payments:view).
- UI: SignupBonusSetting.jsx (Dashboard) — ON/OFF toggle, presets/custom amount, "Bonus records" table. Signup page banner now shows for all signups. Sims: tests/sim_signup_bonus.py, tests/sim_signup_bonus_e2e.py

## 2026-06 — Contact & Support Settings (Admin-only)
- New admin page `/admin/contact` (nav "Contact & Support", adminOnly). 5 fields: owner_mobile, support_mobile, whatsapp_number, support_email, owner_email. Single "Update All Contact Details" button (diff-only save, validation: 10-digit Indian mobile / email).
- Backend: `contact_settings.py` (DB `settings` key "contact", in-memory CONTACT cache loaded at startup + after save), `contact_routes.py` (GET /api/contact/public, GET/PUT /api/admin/contact, GET /api/admin/contact/history). Employees → 403.
- Every changed field → `contact_history` collection + Activity Log action `contact_details_updated` (detail "Label: old → new").
- Dynamic everywhere: Footer, Contact page, WhatsAppFloat, MaintenancePage, AuthShell help box (login/signup), ShareKit/ReferEarnCard/CampaignDetail WhatsApp messages, WelcomeLetter, emails (_wrap/_signature), poster (share_kit), deactivated-account message, owner_email added to withdrawal alert recipients.
- Frontend hook `lib/contact.js` `useContact()` (localStorage cache `rt_contact_v1`, refetch once per load, `refreshContact()` after admin save).
- Tested: iteration_19 (frontend E2E all pass) + curl backend checks. Values reverted to originals after test.
- 2026-06 FIX (on-the-spot update): `/api/contact/public` now reads DB on every call + `Cache-Control: no-store`; HTTP middleware refreshes in-memory CONTACT cache (2s TTL) so every worker/replica, emails and posters use fresh values; frontend hook refetches on every mount/focus with cache-busting param. Verified 3 consecutive fresh loads show new number instantly.
- 2026-06: Customer sidebar 'Customer Support' box removed on user request (confusing for customers). Support details remain in Footer/Contact/Login help/WhatsApp button.

## 2026-06 — Signup Bonus visible from day one (locked Bonus Wallet) + backfill
- Bug: after signup Bonus Wallet showed ₹0 (bonus only credited silently on first approval) → customers confused.
- Fix: `lock_signup_bonus(user)` on OTP verify → txn {type:"bonus", status:"locked", ref SB-…} so Bonus Wallet shows the amount (non-withdrawable). `unlock_signup_bonus(user_id, lead)` on first approved lead → converts to credit (main wallet), sets signup_bonus_paid, logs credited, notifies; duplicate account → status "cancelled" + not_eligible log. `grant_signup_bonus` stays as fallback when no locked txn exists.
- `GET /api/wallet` now returns `signup_bonus: {status: locked|credited|pending|not_eligible|off, amount, ref_id, credited_at}`.
- UI: shared `BonusWalletCard` on customer Dashboard (5th stat card, always visible) and Wallet page.
- Admin: "Give to existing customers" button (POST /api/admin/signup-bonus/backfill) — locks for verified customers without bonus, credits immediately if they already have an approved lead, skips duplicates, idempotent, activity-logged. USER MUST CLICK THIS ONCE ON PRODUCTION.
- Tested: tests/sim_locked_signup_bonus.py (lock→exists, unlock→credited→none, fallback no double credit, dup→duplicate), backfill idempotent via curl, dashboard/wallet screenshots.

## 2026-06 — Secure password reset via email OTP (admin + customers)
- New `password_reset.py` router: POST /api/auth/forgot-password {email, portal} & /api/auth/reset-password {email, code, new_password, portal}; in-panel POST /api/security/reset-password/otp & /api/security/reset-password {code,new_password} (returns fresh token).
- Rules: OTP 6-digit, HMAC-hashed at rest (`pwd_reset_otps`), 5-min TTL, resend cooldown 60s, max 5 sends/15 min → lock, 5 wrong OTPs → 15-min lock (`otp_locks`), new OTP invalidates old, single-use. portal=admin only serves admin accounts (generic response otherwise).
- All-device logout: `users.token_version` bumped on reset; JWT carries `tv`; `get_current_user_from_db` rejects mismatched tokens with 401 "session expired because the password was changed" → frontend interceptor toasts + logs out. Login/verify/employee-login tokens carry current tv.
- Password-changed confirmation email (`send_password_changed_email`). Security logs: password_reset_otp_sent / password_reset_locked / password_reset_via_otp.
- UI: /admin/forgot-password (AdminLogin "Forgot password?" link), ForgotPassword page w/ 5-min countdown + resend timer (portal prop), `OtpPasswordReset` card in SecuritySettings (admin + customer Security pages).
- Tested: tests/sim_password_reset.py (all rules), UI screenshot, real OTP delivered to admin Gmail.

## 2026-06 — Admin login alert (new device / IP)
- `login_alerts.py` `record_admin_login` runs in background on successful admin login: fingerprint = sha256(ip|browser|os) stored in `admin_devices` (per admin). First time seen → Gmail alert (`send_login_alert_email`, to admin email + Contact & Support owner_email) with time IST, device, IP, "Reset admin password" button (→ /admin/forgot-password), admin bell notification (type security), security log `admin_login_new_device`.
- `GET /api/security/status` now returns `devices` (admin only) + detail/ip on logs; Security page shows "Admin login devices" table (`sec-devices`).
- Tested via curl with 3 logins (2 same UA → one alert, 1 new UA → second alert), emails sent without error, screenshot of table.

## 2026-06 — Log out from all devices
- POST /api/security/logout-all (any logged-in user): bumps users.token_version → every other JWT 401; returns a fresh token so the current session continues. Security log `logout_all_devices`.
- Security page (admin): red "Log out from all devices" button in the Admin login devices card (confirm dialog). Tested via curl (A,B → 401, NEW → 200) + UI click.

## 2026-06 — Remove single device
- DELETE /api/security/devices/{fingerprint} (own devices only; 404 otherwise) → removes from `admin_devices`, security log `device_removed`; next login from that device triggers a fresh alert. "Remove" button per row in Security → Admin login devices (confirm). Tested via curl (delete, 404, re-login → alert count +1) + UI click.

## 2026-06 — Signup Bonus amount frozen per customer
- Bug: changing the setting (e.g. 50→100) changed what EXISTING customers saw/received. Fix: `_promised_bonus(u, s)` uses `users.welcome.signup_bonus` (frozen at OTP-verify time) for lock/grant/backfill and the wallet card; current setting applies only to new signups (and legacy accounts with no frozen value). Locked/credited txns always keep their own amount.
- Tested: tests/sim_bonus_amount_frozen.py (old pending 50, old locked 50, new 100; approval credits 50 not 100). Setting restored to 20.
- 2026-06 follow-up: Bonus Wallet no longer has a setting-dependent "pending" state — on first wallet view the customer's amount is frozen (`welcome.signup_bonus`) AND locked as an SB txn (lazy `lock_signup_bonus`), so later setting changes never alter existing customers. Startup migration freezes `welcome.signup_bonus` for customers lacking it. Duplicate accounts show "not eligible ₹0". Re-tested with sim_bonus_amount_frozen.py (legacy account frozen at 50 before change to 100).

## 2026-06 — Full regression before deploy
- iteration_20: 13/13 backend + all frontend checks PASS (contact settings, bonus wallet freeze/backfill, OTP reset rules, session revocation, devices, employee 403). Production data restored (contact defaults, signup_bonus 20/ON, OTP locks cleared, admin password unchanged). Ready to deploy.

## 2026-06 — Admin pagination & dashboard aggregation
- `/admin/dashboard` now uses count_documents + aggregations (no full transactions/withdrawals scans). `/admin/leads`, `/admin/customers` (+ server-side `search`), `/admin/withdrawals` accept `page` & `limit` (10–200, default 50) and return `{items,total,page,limit,pages}`; without `page` they keep the legacy array response.
- Frontend: shared `Pager` component (testids leads-pager / customers-pager / withdrawals-pager with -info/-prev/-next/-page) wired into AdminLeads, AdminCustomers (server search, debounced), AdminWithdrawals. Export count uses total.

## 2026-06 — Home page testimonials slider (customer website only)
- `components/Testimonials.jsx` (12 static Hinglish/English reviews, initials avatars, 4–5 stars, Verified chip) inserted in Home.jsx between Team and CTA. Auto-slides every 3s, pauses on hover/touch, prev/next arrows + dots, responsive 1/2/3 cards. NOT in admin panel, not on other pages. Verified: desktop 4 pages auto-slid after 3.4s, mobile 12 pages, absent on /campaigns.

## 2026-06 — Employee Attendance & Salary Management
- Backend `attendance_routes.py` (router wired with require_employee from employee_routes). Office 10:00–17:00 IST. Collections: `attendance` (unique employee_id+date; check_in/check_out ISO, hours, late, status present|late|half_day|absent|leave|holiday|weekly_off, leave_paid, source self|admin, edited_by, note), `salary_adjustments` (employee_id+month: bonus, incentive, advance, deduction, note, payment_status, payment_date), `users.salary.monthly`.
- Rules: check-in >10:00 → late; hours <4 → half_day; no record on past day → absent (virtual); per-day = monthly ÷ days in month; paid days = present+late+holiday+weekly_off+paid_leave+0.5·half_day; net = per_day·paid_days + bonus + incentive − advance − deduction. No weekly off by default (admin can mark). Admin chooses paid/unpaid per leave.
- Endpoints: employee POST /employee/attendance/check-in|check-out, GET /employee/attendance?month; admin GET /admin/attendance (date|month, employee_id, status), PUT /admin/attendance/{emp}/{date} (activity log `attendance_edited` old→new), GET /admin/attendance/dashboard, GET /admin/salary?month, PUT /admin/salary/{emp} (monthly, log `salary_set`), PUT /admin/salary/{emp}/{month} (adjustments + payment_status, log `salary_adjusted`), exports GET /admin/attendance/export, /admin/salary/export, /admin/salary/slip/{emp} (xlsx/csv/pdf).
- Frontend: /employee/attendance (EmployeeAttendance: live clock, Check In/Out, month summary, table) + tile on Employee workspace + nav "My Attendance" (employeeOnly nav now shown to employees); /admin/attendance (AdminAttendance: AttendanceSummary KPIs, Attendance tab with filters/edit dialog/exports, Salary Sheet tab with Set/Adjust, Mark Paid, Slip PDF, exports); AttendanceSummary (compact) also on Admin Dashboard. Nav "Attendance & Salary" adminOnly.
- Backend verified via curl (check-in/out, admin edits, salary calc, exports 200, activity log, employee 403). Frontend testing via testing agent (iteration_21).

## 2026-06 — Bug fix: wallet adjust (deduct / set ₹0) spinner
- Cause: after pagination, AdminCustomers `load(page)` received the dialog's response object via `onDone={load}` → `page=[object Object]` → 422 → list never reloaded (infinite loader). Fix: `onDone={() => load()}` for WalletAdjustDialog & CustomerEditDialog, `Number(page)||1` guard + `.catch` toast in load (same guard in AdminLeads/AdminWithdrawals). Verified via UI: deduct → zero → add restore, list reloads instantly.

## 2026-06 — Attendance punch emails
- On employee check-in AND check-out, background task `notify_punch` emails (a) every admin + Contact & Support owner_email and (b) the employee (template `send_attendance_email`: employee, date, time, status incl. Late, working hours on check-out). Email failures are logged, never block attendance.
- Employees now have a real **Email / Gmail** field (create + edit in Admin → Employees; backend validates format + uniqueness). Default placeholder `<username>@employee.radhikatraders.net` is undeliverable → admin must set a real email for employees to receive mails. rahul.k (preview) set to bhatiharish276+rahul@gmail.com.

## 2026-06 — Salary paid email with proof
- Salary Sheet "Mark Paid" now opens PayDialog (sal-pay-dialog): proof screenshot upload (ImageUpload → sal-pay-proof) + optional UTR → PUT /admin/salary/{emp}/{month} {payment_status:"paid", proof_url, utr}. On transition pending→paid, background `send_salary_paid_email` to employee: amount credited, month, monthly salary, paid days, bonus, deductions, payment date, UTR, "View payment proof" link. No duplicate mail on re-save; "proof" link shown in sheet row; proof_url/utr returned in salary rows. Marking pending again uses confirm().

## 2026-06 — Statement date range (customer + admin)
- `_statement_range(preset, date_from, date_to)`: presets today | yesterday | weekly (7d) | monthly (30d) | 3m | 6m | 1y | all | custom (both dates required → 400 otherwise), IST day bounds. `GET /api/statement` and `GET /api/admin/customers/{uid}/statement/download` accept `preset`, `date_from`, `date_to`; PDF shows "Statement Period", txn count, credits/debits in period; filename includes range tag.
- Frontend: shared `StatementRangePicker` + `useStatementRange` (testids stmt-range-<preset>, -from, -to; admin dialog uses adm-stmt-range-*). Used on customer /statements page and admin CustomerStatementDialog. Verified via curl (row counts per preset) + UI downloads.

## Update (June 2026) — Admin login link hidden
- Public "Admin Login →" link removed from Footer, Maintenance page and Employee Login page. Admin login is reachable ONLY via direct URL `/admin/login` (user mandate: no public button anywhere).
- Brute-force lockout upgraded (June 2026): LOGIN_LOCK_MINUTES 30→15, 5 attempts. Admin portal lock is ACCOUNT-WIDE (identifier `admin:{email}`, IP-independent) so IP rotation cannot bypass; customers remain per IP+email. On admin lock: security_log + in-app notification + email alert (send_login_locked_email → owner Gmail) via asyncio.create_task (BackgroundTasks don't run when HTTPException raised). Password reset (OTP) already clears login_attempts → instant unlock. AdminLogin.jsx shows `admin-lock-banner` on 429.
- Referral limit behaviour changed (June 2026, user mandate): when referrer's daily/monthly limit is full, signup via the link STILL succeeds (no error). `apply_referral_limit()` (server.py, called in verify-otp before marking verified) marks the new user `referral_limit_exceeded: "daily"|"monthly"`, sets bonus-paid flags so neither REF- nor DREF- payout is made, but keeps `referred_by_user_id` for tracking. Unknown referral code no longer errors — account created without referrer. ReferEarnCard shows "No bonus · daily/monthly limit" badge. Sim: backend/tests/sim_referral_limit.py.
- Team Photos admin module (June 2026): `backend/team_routes.py` (GET /api/team/public, GET/PUT /api/admin/team; settings key "team": visible, eyebrow, heading, description, photos[{url,caption}] max 12). Admin page /admin/team (AdminTeam.jsx) — upload/reorder/remove/caption photos, edit heading text, hide toggle. Homepage uses components/TeamSection.jsx (first photo = large). Defaults = original 4 /images/team-N.jpeg. fileUrl() now passes through "/images/" paths.
- Profile photo (June 2026): users.avatar_url (must start with /api/files/), exposed in public_user; PUT /api/profile accepts avatar_url ("" removes). components/AvatarUpload.jsx exports `UserAvatar` (circle img or gradient initial) and `AvatarUpload` (Profile page). Avatar shown in DashboardLayout sidebar (all roles) and Admin Customers list. All image inputs use accept="image/*" ONLY (no extensions, no capture) — on Android Chrome this opens the Photo Picker (gallery) directly; adding extensions like .heic makes Chrome fall back to the generic Camera/Files chooser; HEIC/HEIF added to MIME_TYPES.
- Photo Crop Tool (June 2026): `react-easy-crop` added. components/AvatarCropDialog.jsx — round crop, drag/pinch, zoom slider (1–4x), 90° rotate; outputs 512x512 JPEG blob via canvas. AvatarUpload now: pick file → FileReader dataURL → crop dialog → upload cropped blob → PUT /profile. Max original file 15 MB.
- Sidebar avatar upload (June 2026): `useAvatarPicker()` hook + `SidebarAvatarButton` in AvatarUpload.jsx; DashboardLayout sidebar card avatar is clickable (camera badge) for ALL roles (customer/admin/employee) → picker → crop → PUT /profile. Profile page AvatarUpload kept too.
- Dynamic Working Hours (June 2026, attendance_routes.py): office 10–5, REQUIRED_MINUTES=420, AUTO_CLOSE 18:00 IST. derive() computes late_minutes, worked_minutes, extra_minutes (after 5 PM), adjusted_minutes=min(late,extra), short_minutes=max(0,420-worked), paid_fraction=min(1,worked/420). status: present (=Full Day, 7h+ any arrival) | short_hours (minute-wise deduction) | checkout_missing (no manual checkout; auto_close_stale() lazily flags at/after 6 PM; paid_fraction 0 until admin enters actual checkout via PUT /admin/attendance/{emp}/{date} status=present). Old HALF_DAY_HOURS rule removed; half_day only by admin (50%). Legacy "late" status = full day. Admin table shows Check-In, Manual Check-Out, Duration, Late/Extra/Adjusted/Short min, Status, Deduction (per_day*(1-frac)). Salary row adds short_hours, short_minutes_total, short_deduction, checkout_missing, pending_review_deduction. Sim: backend/tests/sim_working_hours.py.
- Manual Status Override (June 2026): PUT /admin/attendance/{emp}/{date} — admin's status is FINAL (manual_override=True, auto_status stores what logic would give). Options: present, late, half_day, absent, leave, holiday, weekly_off, plus short_hours (= "use automatic minute-wise"). Actual check-in/out times + minute metrics kept. status_history[] {old_status,new_status,edited_by,edited_at,remark,check_in,check_out} pushed per edit; shown in Edit dialog "Change history" and table note ("Manual: X → Y · by · time"). auto_close_stale() skips manual_override records; employee check-out keeps manual status (updates times/auto_status only).
- Check-out emails (June 2026): notify_punch kinds in/out/auto. Manual check-out → email (Check-In, Manual Check-Out, Duration, Short min, Status) to admin(s)+owner+employee (deduped by email). Auto-close at 6 PM → "Checkout missing" email to admin + employee, fired from auto_close_stale via asyncio.create_task. Fixed bug: sessions started after 6 PM were instantly auto-closed; now only check_in < 18:00 (or previous dates) close.
- Bug fix (June 2026): Salary "Set / Adjust" dialog lost focus after 1 keystroke (keyboard closed on mobile) — the `F` input component was defined inside AdjustDialog, so it remounted on each render. Hoisted to module scope (SalaryTab.jsx). Rule: never define components inside components.
- Backdated attendance (June 2026): Admin → Attendance tab → "Mark / Backdate Attendance" button (att-mark-btn): pick employee + any past date (max today) → opens EditDialog (same manual-override PUT). Backend rejects future dates (400). Salary sheet for that month recalculates instantly. Only admin can mark/backdate; employees still only check-in/out for today.
- Yearly Salary Summary (June 2026): GET /api/admin/salary/yearly?year → months[] (Jan..current) with total/paid/pending/paid_days + per-employee net & status, totals, current vs previous month; export /api/admin/salary/yearly/export?year&format. Frontend: Admin Attendance → "Yearly Summary" tab (YearlyTab.jsx): year picker, KPIs, this-vs-last-month delta, 12-month × employee table with LIVE badge on current month, footer totals, XLSX/CSV/PDF.
- Multi-month Salary Statement (June 2026): GET /api/admin/salary/statement/{emp}?from_month&to_month&format=pdf|xlsx|csv — month-wise rows + TOTAL (landscape PDF, DejaVu ₹). Salary Sheet row button "3/6/12 Mo" → StatementDialog.jsx (presets Last 3/6/12 months or custom range). Validates from<=to, caps 36 months, ignores future months.
- FINAL SALARY SPEC (June 2026, attendance_routes.py): SALARY_DAYS=30 → daily rate = monthly/30 everywhere (per_day_of, salary_row). Sunday = paid weekly off (no record → weekly_off, no deduction). Worked Sunday → status sunday_worked (derive auto-sets on Sundays; admin can set) → sunday_extra = per_day × fraction (half_day on Sunday = 50%). Final = Base + sunday_extra + bonus + incentive − attendance_deduction(per_day×deduct_days: absent/unpaid leave/checkout_missing=1, half=0.5, short=minutes/420) − advance − fixed deduction − date_deductions. Salary is computed live, so old records auto-recalculate; POST /admin/salary/recalculate re-derives attendance metrics. Date-specific deductions: POST/DELETE /admin/salary/{emp}/{month}/date-deduction (salary_adjustments.date_deductions[]). Publish/finalize: PUT .../publish {published} → employee GET /employee/salary shows ONLY published months (no admin notes). Audit: salary_audit collection (types monthly_adjustment, payment, date_deduction[_post_finalize], date_deduction_removed, published, unpublished, post_finalize_change) with previous_final/new_final/admin/reason; GET /admin/salary/audit. Frontend: SalaryTab (new columns, Publish button, Recalculate, DateDeductions in AdjustDialog), MySalary.jsx on employee attendance page (published only; no running salary).
- Salary emails (June 2026): PUT .../publish → send_salary_published_email (full breakdown, "Payment pending", link to employee panel) unless already paid. Mark Paid (set_adjustments newly_paid) → auto-publishes if not published, then send_salary_paid_email (breakdown + payment date, UTR, proof link). Employee MySalary shows "✓ Paid <date>" + UTR + proof link. Both emails only to employee's own email.
- Performance pass (June 2026): GZipMiddleware (min 1KB), contact-settings refresh TTL 2s→60s (was a DB read per request), Cache-Control immutable on /api/files/*, extra Mongo indexes (users.role, leads.status/user_id, transactions.created_at, withdrawals.status/created_at, attendance.date/status, salary_audit, login_history, security_logs, files.storage_path), fewer Google font weights, GENERATE_SOURCEMAP=false + INLINE_RUNTIME_CHUNK=false in frontend/.env for smaller prod build. Measured backend APIs ~100–160ms, login ~200ms (bcrypt 10 rounds in thread). Preview uses unminified dev bundle — production build is much faster.
- Absent/joining fixes (June 2026): summarize(items, month, today, start_date): today is NOT counted absent until 6 PM IST auto-close; days before employee joining (joining_date or users.created_at) = pre_joining_days (unpaid, not "absent"); deduct_days capped at 30. salary_row: month entirely before joining → not_joined=True, all zeros. Yearly summary starts from earliest joining month and skips not_joined rows ("—"). New earned_to_date = per_day×paid_days so far + sunday_extra + bonus − manual adj → "Earned till today" column + dashboard "Pending till today" (salary_projected = month total).
- Bug fix (June 2026): Sunday Extra showed ₹0 when the Sunday session was short (e.g. 2-minute test check-in/out) because summarize() used the stored minute-wise paid_fraction. Now Sunday worked = +1 daily rate ALWAYS (half_day on Sunday = +50%), never minute-wise. Verified via curl: 2-min Sunday → +₹500 (per_day 500), half_day → +₹250.
- Attendance Reminder cron (June 2026): `.emergent/crons.yml` → "0 10 * * 1-6" Asia/Kolkata POST /api/cron/attendance-reminder (Bearer WEBHOOK_CRON_SECRET from backend/.env, constant-time compare, 401 otherwise; idempotent via `cron_runs.run_id` from X-Webhook-Id; 202 ack + BackgroundTask). run_attendance_reminder: skips Sunday; for each active employee (not deleted/disabled/inactive, has email, joined ≤ today) with no attendance record today and no reminder today (`attendance_reminders` employee_id+date) → send_attendance_reminder_email (Check In Now button → https origin /employee/attendance). Verified: 401 without/wrong token, 202 + 1 email sent (Resend id), duplicate run_id → duplicate:true, second run same day → 0 emails.
- Campaign Live email redesigned for Gmail Primary (June 2026): send_campaign_live_email now uses `_plain()` (no banner/boxes/buttons/colours, looks like a personally typed message), subject "{First}, I have added {offer} to your account" (no promo words), one link only (personal referral link), plain sign-off with WhatsApp number. Test send OK (Resend id). Broadcast/other emails unchanged.
- Publish = salary for days present till today (June 2026, user mandate): salary_row adds `payable_now` (= min(earned_to_date, final) for the running month; = final for completed months), `in_progress`, `as_of`. employee_view() maps net_payable→payable_now for GET /employee/salary, publish email, paid email, published_final/audit/activity amounts. MySalary card shows "Salary till <date> · N paid days" + amber note for running month; SalaryTab publish confirm shows payable_now vs full-month total. Admin Salary Sheet columns unchanged. Verified via curl: Oct (running) employee sees 0.00 (=500×1 + 500 bonus − 1000 advance test data), Sep (past) payable_now == net_payable 1500.
- Admin panel speed pass 2 (June 2026): frontend/src/lib/api.js custom axios adapter = 30s in-memory GET cache (revisits render instantly; any non-GET clears cache; /notifications, /auth/me, /files/, blob/export/statement/slip never cached; cleared on rt:logout; `noCache:true` per request opt-out). ADMIN_CHUNKS prefetch now includes Employees/Attendance/ActivityLogs/Wallets/Contact/Team (these were downloaded on first click before). Indexes: activity_logs.actor_role, attendance_reminders.date, cron_runs.run_id. Tested iteration_26 (backend 4/4, all UI flows pass incl. cache invalidation after edit).
- Sunday Extra fix 2 (June 2026): admin marking a NON-Sunday date as "Sunday Worked" (e.g. Saturday 3 Oct test on live) now also gets +1 daily rate extra (summarize(): non-Sunday sunday_worked → paid 1.0 + sunday_extra_days += 1). Before, only real Sundays got extra, so "Sun Worked 1 / Extra ₹0" appeared. Verified via curl (Saturday → +₹500).
- Office Timing settings (June 2026): backend/office_timing.py holds start/end/auto_close (defaults 10:00/17:00/18:00, persisted in settings key office_timing, loaded at startup). REQUIRED_MINUTES 420 & Sunday weekly-off fixed. GET/PUT /api/admin/attendance/settings (validate end ≥ start+7h, auto_close > end; activity log office_timing_changed). All late/extra/auto-close logic + emails + employee page + att-rules strip read the live values. Frontend: components/attendance/OfficeTimingCard.jsx on /admin/attendance (testids office-timing-card/-current/-save, office-start/-end/-auto-close). Tested iteration_27.
- Attendance Mode / Geofence + Selfie (June 2026): backend/attendance_policy.py — settings key attendance_policy {mode normal|gps|gps_selfie, office_lat/lng, radius_m 100, selfie_retention_days 60, office_label}; per-employee override users.attendance_mode (null=global); mode_for() falls back to normal if office not set. verify_punch() gate in check-in/out (PunchIn body {lat,lng,accuracy,selfie}; 403 outside radius / no GPS, 400 missing selfie; accuracy>300m rejected; tolerance min(acc,20m)). Stores gps_in/gps_out {lat,lng,accuracy_m,distance_m,radius_m}, selfie_url (/api/files/radhika-traders/selfies/...), verify_mode. Endpoints GET/PUT /admin/attendance/policy, PUT /admin/attendance/policy/employee/{id}, POST /cron/selfie-cleanup (crons.yml 02:30 IST daily; marks files is_deleted, deletes object, sets selfie_expired; skips checkout_missing). Employee GET /employee/attendance returns policy{}. Frontend: AttendancePolicyCard.jsx (mode picker, office location w/ "Use my current location", radius, retention, per-employee select), SelfieDialog.jsx (getUserMedia front cam → 640px JPEG) + getLivePosition(), EmployeeAttendance flow (normal → unchanged; gps → position; gps_selfie → position + selfie dialog), AttendanceTab "GPS / Selfie" column with thumbnail. Sim: backend/tests/sim_attendance_policy.py (20/20 PASS).
- iteration_28: frontend testing agent verified Attendance Mode UI end-to-end (mode picker gating, office location + save/persist, employee GPS block far/allow near with mocked geolocation, GPS column, gps_selfie chip + selfie dialog, per-employee override, restore). Policy left at normal with office lat/lng saved (preview test coords).
- Punch emails now include GPS + selfie (June 2026): notify_punch(emp, rec, kind, origin) adds "Location: N m from office (within R m · GPS ±A m)" row for gps modes and a "View check-in selfie" link (https origin + selfie_url) on check-in mails to admin + employee. Test mail sent OK.
- Attendance policy defaults (June 2026, user): radius 150 m, label "Radhika Traders, Agar", mode normal, office lat/lng NOT set (admin sets via "Use my current location" at office or Google Maps coords).
- Office location set from owner Google Maps link (June 2026): 23.721839, 76.018929 (Radhika Traders, Agar), radius 150 m — baked into attendance_policy.DEFAULT so production gets it on first load; preview settings doc updated too. Mode remains normal until admin switches.
- Employee KYC (June 2026): backend/employee_kyc_routes.py (collection employee_kyc, unique per employee_id; fields full_name/employee_code auto from user, mobile, father_name, email, dob (18–80), address, aadhaar (Verhoeff), pan (individual P), ifsc (format + Razorpay lookup → bank_name/branch), bank_account + confirm; status pending|verified|rejected, enabled, rejection_reason, verified_at/by, history[]). Employee: GET/POST /employee/kyc (locked when verified; blocked when disabled; resubmit after reject). Admin: GET /admin/employee-kyc?status (counts + not_submitted), GET/PUT /admin/employee-kyc/{id} (edit), PUT .../verify, .../reject {reason}, .../enable {enabled}, DELETE (archived to employee_kyc_deleted). Emails send_employee_kyc_email on verify/reject. Frontend: pages/employee/EmployeeKyc.jsx (KycForm with inline validation + live IFSC lookup, status card, testids kyc-*), pages/admin/AdminEmployeeKyc.jsx (tabs, table, View/Edit modals, Verify/Reject(prompt)/Enable-Disable/Delete, testids ekyc-*), nav "Employee KYC" (admin) / "My KYC" (employee), tile on employee workspace. Sim: tests/sim_employee_kyc.py 25/25 PASS.
- iteration_29/30: Employee KYC frontend fully verified (two browser contexts; note: admin & employee share localStorage rt_token, so same-context login logs the other out — expected). All flows pass; DB clean.
- Fix (Oct 4 Sunday report): admin Attendance tab virtual rows for days without a record were always "Absent" with per-day deduction — even on Sundays and for today before auto-close. absent_row() now → Sunday = Weekly Off (no deduction), today before auto-close = "Not in yet" (status not_in, no deduction), else Absent. STATUS_META.not_in added (excluded from filter). office_timing/attendance_policy now refresh from DB every 5s via middleware (multi-worker/replica safe); /employee/attendance + settings/policy excluded from frontend GET cache.
- Sunday extra now MINUTE-WISE (user decision, Oct 4): sunday_extra_days += min(1, worked/420) when check-in/out times exist (7h = full daily rate, 3.5h = 50%, 2 min ≈ ₹2.4); admin manual "Sunday Worked" without times = full; manual Half Day = 50%. Verified via curl on 2026-09-27.
- Auto Half Day (Oct 4, user): derive() marks status half_day with auto_half_day=True when worked < 210 min (HALF_DAY_MINUTES) on non-Sundays; pay stays minute-wise (paid_fraction() uses stored fraction for auto half days; manual Half Day = 50%). short_day_fraction includes auto half days. Verified: 3h → Half Day ₹285.7 deducted (of ₹500), 3h29m → Half Day, 3h30m → Short Hours ₹250, 7h → Present. Old records re-derive via Salary Sheet "Recalculate".
- GPS + Selfie mode now requires selfie on BOTH check-in and check-out (Oct 4, user): verify_punch stores selfie_url (in) + selfie_out_url (out); emails link the respective selfie; admin table shows two thumbnails (green=in, red=out), gps_label "selfie in · selfie out"; cleanup removes both. SelfieDialog takes kind prop. Sim 22/22 PASS. Policy restored to normal; office coords in preview restored by sim to pre-test values.
- Attendance nudges (Oct 4): (1) In-app banner components/AttendanceNudge.jsx on every employee page via DashboardLayout — server-computed `nudge` in GET /employee/attendance (nudge_for): checkin (no record, after office start, before auto-close, shows minutes late) / checkout (checked in, no out, after office end); CTA to /employee/attendance, dismiss = 20 min (sessionStorage), refresh every 5 min. (2) Email cron replaced: crons.yml attendance-nudges "*/15 9-19 * * 1-6" → POST /api/cron/attendance-nudges (old /cron/attendance-reminder path aliased): check-in reminder after office start, check-out reminder (send_checkout_reminder_email) after office end — one of each per employee per day (attendance_reminders.kind). Respects configurable office timing. Harness tests/sim_nudges.py 11/11 PASS (frozen Monday clock).
- Email reach safeguard (Oct 4): real_email(u) helper — placeholder username@employee.radhikatraders.net never used as recipient (punch mails, nudges, salary publish/paid). employee_out now includes email; Admin Employees list shows "⚠ No email — attendance / reminder mails won't reach" when missing. Admin side always gets punch mails (all admin users + owner_email).
- Disabled/deleted employees (Oct 4): employees(active_only=True) for dashboard headcount; virtual Absent/Not-in rows only for active employees; nudges/reminders already skipped disabled/deleted/inactive. Disabled employee cannot log in → no punch mails. Past-month salary sheets still include disabled (final settlement). Verified via PATCH /admin/employees/{id} status toggle.
- Sidebar redesign (Oct 4): nav.js items carry `group` (Campaigns / Customers / Payments / Communication / Team & HR / Website & Settings; Dashboard standalone). DashboardLayout: accordion (one group open; active route group auto-opens; testids side-group-<slug>, side-<label-slug>), compact 13px rows, desktop sticky w-60 with internal scroll, mobile = slide-in drawer (dash-drawer, dash-drawer-backdrop, dash-drawer-close) with body scroll lock; closes on route change. Customer/employee flat navs render unchanged (no groups).
- iteration_31: sidebar verified desktop+mobile (accordion, drawer, no overflow, logout). Fix: employee nav now flat (group stripped in navForUser) per spec.
- Signup Terms consent (Oct 5, customer only): components/PartnerTerms.jsx (15 clauses, PARTNER_TERMS_VERSION 2026-10), TermsConsent.jsx (collapsible scroll box + single checkbox, testids terms-consent/terms-toggle/terms-scroll/terms-checkbox/terms-link), public /terms page. Signup: Send OTP disabled until checkbox; backend /auth/register requires accepted_terms (400 otherwise) and stores users.terms_accepted {version, accepted_at}. Admin panel untouched.


## Remember Me (Login details save) — Oct 2026
- Checkbox "Login details save rakho (baar-baar na mange)" on Customer (/login), Admin (/admin/login) and Employee (/employee/login) pages.
- Ticked → identifier+password stored (base64) in localStorage key `rt_remember_<portal>`; form auto-fills next visit, checkbox stays ticked. Unticked → cleared. Logout does not clear it.
- Files: `src/lib/rememberLogin.js`, `src/components/RememberMeCheckbox.jsx`. Test IDs: login-remember / admin-remember / employee-remember.


## Speed Optimization — Oct 2026
- Root cause of 3-4s panel opens in production: ~0.6-0.9s per API round trip (India -> US origin via Cloudflare) × request waterfalls (dashboard -> 6× /settings/public second wave; customers 250ms debounce; nudge + page duplicate /employee/attendance).
- api.js: GET cache TTL 60s, in-flight dedupe, order-independent cache key, `prefetchApi`. Any write clears cache. `/employee/attendance` now cacheable.
- lib/prefetch.js: ROUTE_DATA map (url+params per panel). Background sequential warm-up 3.5s after login (ChunkPrefetcher) + sidebar pointerdown/mouseenter prefetch. Result: Customers/KYC/Wallet open in ~130-230ms with zero network after warm-up.
- AdminDashboard warms settings/attendance-dashboard/signup-bonus-log in parallel; AdminCustomers no debounce on first load.
- Backend: GET /api/admin/kyc paginated {items,page,pages,total,limit,counts}; AdminKyc.jsx uses Pager (kyc-pager*) + server counts. compute_wallet & admin_dashboard use asyncio.gather. New compound indexes (users role/email_verified/account_status/created_at; users role/kyc.status/kyc.submitted_at; transactions user_id+type / user_id+created_at; withdrawals user_id+status; notifications; leads; activity_logs).
- Tested: iteration_33 (backend 8/8, frontend all flows pass).


## One Device = One Rewarded Account (anti-referral-abuse) — Oct 2026
- Decision (user): account creation is NEVER blocked; a 2nd signup from the same device gets NO referral bonus, NO dedicated payout, NO signup bonus. Same-IP is info-only (CGNAT in India).
- Frontend: `lib/device.js` (fingerprint hash of UA/screen/timezone/canvas/WebGL + persistent `rt_device_id` in localStorage). Signup.jsx sends `device_fp`, `device_id` with /auth/register.
- Backend: `signup_device {fp,id,ip,ua,at}` stored at register. `apply_device_rule(email)` runs in verify-otp before referral payouts: sets `signup_flags {same_device, dup_of, dup_user_id, same_ip_with[]}`, and for dup → referral_bonus_paid/dedicated_referral_paid=True, referral_limit_exceeded="device". `_signup_dup` also returns (dup,"device") so signup bonus is logged not_eligible. New indexes on signup_device.fp/id/ip.
- Admin: GET /api/admin/suspicious-signups → {device_groups, ip_groups, blocked_count, tracked}; page /admin/suspicious-signups (nav: Customers → Suspicious Signups). Customers table shows "Dup device" badge (customer-dup-device-<id>). ReferEarnCard shows "No bonus · same device".
- Sim: backend/tests/sim_device_rule.py (verified: 2nd account flagged, no REF credit, admin group count 2).


## App Lock (PIN + Fingerprint) — Oct 2026
- All panels (customer/employee/admin). Mandatory 4-digit PIN setup on first login; lock screen on every fresh app open (sessionStorage `rt_unlocked_<uid>`) and after 5 min in background (`rt_hidden_at`). Weak PINs (1234/0000/4321/same digits) rejected. 5 wrong -> 30 min lock; Forgot PIN -> email OTP (10 min) -> new PIN. Settings: Change PIN, Enable/Remove fingerprint (per device/domain), Lock now, Turn off/on (PIN required).
- Fingerprint/Face: WebAuthn platform authenticator (py_webauthn 3.0.1). RP ID = request host; origin must be https & match. Credentials in `webauthn_credentials` (user_id, credential_id, rp_id), challenges in `webauthn_challenges` (TTL), matched by clientDataJSON challenge (StrictMode-safe).
- Backend: `app_lock_routes.py` (/api/app-lock/status, pin/set, pin/unlock, forgot, reset, disable, enable, biometric/register|unlock options|finish, DELETE biometric). Wrong PIN = HTTP 400 (401 would log out via axios interceptor). `public_user` exposes app_lock {configured, enabled}.
- Frontend: components/applock/{AppLockGate,AppLockSettings,PinPad}.jsx, lib/{webauthn,appLockState}.js; gate mounted in ProtectedRoute; settings in Profile, /admin/security, /employee.
- Test PINs: admin 2580, employee 2580, customer 2468 (see test_credentials.md). Tested: iteration_34 (backend 13/13, frontend flows pass); biometric verified by main agent with CDP virtual authenticator.


## Professional App Opening (Splash) — Oct 2026
- Reference: user shared a Click2Track video; wanted a professional opening. Implemented inline HTML splash in public/index.html (#rt-splash: dark #0B0F17, red radial glow, grain, logo mark pop with 2 pulsing rings, wordmark, tagline, gradient progress bar, footer chips). Renders before JS; min 1.3s; fades 0.5s; safety auto-dismiss 9s.
- Handover: App.js `SplashDismiss` + `Fallback` (holds splash until first lazy route renders; Fallback itself is a light logo-pulse + top progress bar). `window.__rtSplashDone()`.
- Entrance motion: `.rt-enter` (+ -1/-2/-3 stagger) in index.css; applied to AuthShell (logo/title/form/support box), DashboardLayout <main> (keyed by pathname), lock screen card. App-lock loading state shows pulsing logo on dark. sw.js cache bumped to rt-pwa-v3. PWA manifest background matches splash (#0B0F17).


## Admin: Change Customer Login Email (OTP-gated) — Oct 2026
- PUT /api/admin/customers/{uid}/email {new_email, reason} (super admin only): validates unique/different, sets `email` + `pending_email_verification {old_email, changed_by, changed_at, reason}`, bumps token_version (logs customer out everywhere), notifies OLD email, security log + activity log.
- Login: password OK + pending flag -> returns {otp_required:true} and sends OTP (purpose email_change, 10 min, 45s throttle) to the NEW email. POST /api/auth/login/verify-email-otp {email,password,code} -> clears flag, pushes `email_history`, returns token. POST /api/auth/login/resend-email-otp.
- UI: CustomerEditDialog Profile tab -> "Change email" (admin only) inline form + pending banner; Change Log tab shows "Login email changes"; Customers table badge "Email unverified" (customer-email-pending-<id>). Login.jsx shows "Verify your new email" OTP step (login-email-otp*, back/resend).
- Note: OTP emails to @example.com are rejected by provider (test env); testers read code from otp_codes collection.


## PWA Direct-to-Dashboard — Oct 2026
- Installed app (standalone display-mode / navigator.standalone / ?source=pwa) opening at "/" redirects to the user's panel (customer /dashboard, employee /employee, admin /admin) or /login if logged out. Website visits in browser unchanged. Component: components/PwaEntry.jsx (mounted in App.js). manifest shortcuts now Dashboard / My Wallet / My Leads with ?source=pwa. Website still reachable from the app via logo/menu links.


## Weak-Network Resilience — Oct 2026
- api.js: 25s timeout; GETs auto-retry 3x (700ms backoff) on network error/timeout/502/504; last good JSON per GET persisted in localStorage (`rt_api_persist_v1`, ≤1.2MB, skips `_t` cache-busted keys) and served (flagged `stale`) when the network fails; events rt:net-degraded / rt:net-ok. Offline/timeout errors get a human `detail` message (status 0) so every existing toast reads well. clearApiCache wipes persisted data on logout.
- components/NetworkBanner.jsx (mounted in App): offline (dark) / weak connection (amber, "showing saved data from HH:MM") with Retry; auto-hides on first successful request.
- sw.js v4: navigation network-first with 4s timeout → cached shell; hashed JS/CSS/images cache-first; Google Fonts stale-while-revalidate.
- Verified: wallet page offline shows ₹45 + transactions from saved copy with banner; back online banner disappears; offline write shows clear message; retry succeeded after reconnect.


## Install App card on Login/Signup — Oct 2026
- components/InstallAppCard.jsx rendered at bottom of AuthShell (customer Login/Signup/Forgot pages; hidden on Admin login via showInstall={false}; Employee login shows it with installAudience="employee" copy (attendance/salary/KYC); hidden inside the installed app). Android/Chrome: one-tap install via captured beforeinstallprompt (`triggerInstall`), else toast with Chrome menu steps; iPhone: Share → Add to Home Screen guide. Test id install-app-card / install-app-btn / install-app-ios.


## Footer Social Links (admin-editable) + Telegram — Oct 2026
- contact_settings.py FIELDS now include instagram_url, facebook_url, youtube_url, telegram_url (kind "url", https auto-prefixed, telegram optional/blank = hidden). Exposed via /api/contact/public and editable in Admin → Contact & Support (ContactSettings.jsx renders url inputs). Defaults = previous hardcoded links.
- Footer.jsx "Follow Us": colourful gradient buttons (WhatsApp green, Instagram pink/purple, Facebook blue, YouTube red, Telegram sky) with hover lift; links read from useContact(); Telegram only shows when a link is set. Test ids footer-whatsapp/instagram/facebook/youtube/telegram, container footer-social.


## Separate Sessions + Three Installable Apps — Oct 2026
- Problem: one shared `rt_token` meant logging out of any panel logged out all. Now lib/portal.js keeps independent sessions per portal: `rt_token_customer|employee|admin` (+ `rt_user_*`), portal derived from URL (/admin*, /employee*, else customer). Staff fallback: /admin pages use the employee token if no admin token (employees with RBAC permissions keep working). AuthContext.switchPortal driven by PortalSync (App.js) on route change; old `rt_token` auto-migrated once. api.js attaches the current portal's token; 401 clears only that portal.
- Three PWAs on one origin: manifest.json (Radhika Traders, scope "/"), manifest-employee.json ("Radhika Traders Employee", scope /employee/, green EMPLOYEE badge icons), manifest-admin.json ("Radhika Traders Admin", scope /admin/, red ADMIN badge icons). index.html swaps <link rel=manifest id=rt-manifest> by pathname before load. PwaEntry handles /employee and /admin standalone starts. InstallAppCard shows on all three login pages with audience copy. sw.js v6.
- Verified: 3 simultaneous logins; employee logout leaves customer+admin logged in; customer logout leaves admin.


## Hidden Staff Panel Links — Oct 2026
- lib/gate.js: GATES = { admin: "rt-control-hb27", employee: "rt-team-9k4e" }. /admin/* and /employee/* render a 404-look (`hidden-page`) unless the device has opened its secret link once (localStorage rt_gate_<portal>) or the app runs standalone (installed PWA). GateEntry route (/<slug>?next=...) grants access and forwards to login/next. Admin → Security shows both links with Copy (hidden-links-card).
- Email links updated: attendance reminders / salary published → /rt-team-9k4e?next=/employee/attendance; admin withdrawal alert → /rt-control-hb27?next=/admin/withdrawals. Staff manifests: scope "/", start_url via the secret link. Credentials unchanged; backend still blocks cross-role logins.
- Fix (Oct 2026): manifest now also switches at runtime (PortalSync) and index.html maps the gate slugs → correct staff manifest, so opening /rt-control-hb27 or /rt-team-9k4e installs "Radhika Traders Admin"/"Radhika Traders Employee" (not the customer app). Verified: direct /admin/login & /employee/login → 404; gate links → login → existing credentials work → App Lock PIN screen.

## Three Separate Installable Apps — scope fix (Oct 2026)
- Root cause of "all three install as one app / names overwrite": all manifests had scope "/" and Chrome Android blocks installing a PWA whose start_url is handled by an already-installed WebAPK (WebappsClientAndroid::DoesNewWebAppConflictWithExistingInstallation → WebApkValidator.queryFirstWebApkPackage, scope-based intent filter).
- Fix: disjoint scopes. Customer app moved to /app/* (manifest.json id/scope "/app/", start_url /app/dashboard); admin scope /admin/ start /admin/?source=pwa; employee scope /employee/ start /employee/?source=pwa. Public site (/, /campaigns, /campaign/:slug, /join/:slug, /about...) stays outside every scope.
- App.js: LEGACY_CUSTOMER_PATHS → LegacyRedirect to /app/* keeping query (old /signup?ref=CODE links keep working). All internal links/nav updated (sed), prefetch.js keys, ReferEarnCard link, backend emails/notification links → /app/*. PwaEntry grants the staff gate when launched standalone. sw.js cache v8. Manifest also switches at runtime (PortalSync) + index.html maps gate slugs.

## Fix: Withdrawal "Mark Paid" / Salary "Pay" proof upload hanging (Oct 2026)
- Root causes: (1) `put_object`/`get_object` (requests, sync) were called directly inside async handlers → blocked the whole event loop while a 3–6 MB phone screenshot uploaded, and object storage occasionally answered 500 after ~30s with no retry → "page stuck". (2) Withdrawal paid email was awaited inline (up to 3×30s) before responding.
- Fixes: storage calls wrapped in `asyncio.to_thread` (server.py upload/serve/share-kit, attendance_policy selfie); `put_object` retries 5xx/timeouts 3× with backoff; payment email moved to BackgroundTasks; client-side image compression in ImageUpload.jsx (≤1600px JPEG) with "Uploading…"/"Saving…" states; MarkPaidDialog & Salary PayDialog scroll on small screens (max-h-[92vh]). Verified: 188 KB upload 0.4s, PATCH paid 0.25s, UI flow upload→confirm→"Marked paid".
- Follow-up (Oct 2026): the REAL "page दब रहा है" bug from the user's phone screenshot — on mobile the Mark Paid / Salary Pay dialogs were rendered off-screen (only the dim overlay visible). Root cause: `<main class="rt-enter">` page-enter animation used `animation-fill-mode: both`, so Chrome kept a (identity) transform on <main> forever → <main> became the containing block for every `position: fixed` dialog inside it, so dialogs were positioned relative to the scrolled page, not the viewport. Fix: `.rt-enter` / `.rt-fade-up` now use fill-mode `backwards` (transform released after the 0.38s entrance). Verified on 390px viewport: both dialogs centered in view.

## Bug batch (Oct 2026) — share phone, sidebar DP, team toggle, attendance mails
- Share captions (ShareKit, ReferEarnCard, CampaignDetail) now print the **customer's own mobile** (`user.mobile`, fallback admin WhatsApp) instead of the admin's number.
- Sidebar profile-photo button: `SideLinks`/`SidebarCard` were inline component definitions inside DashboardLayout → remounted on every layout re-render, dropping the crop dialog / file-input mid-flow. Hoisted to plain JSX (`sideLinks`, `sidebarCard`).
- Admin → Team Photos: "Show Team section on homepage" switch now **auto-saves** (PUT /admin/team) with a toast + state text; verified public API flips immediately.
- Attendance emails: logic sends to all admins + employee's REAL email; employees created without a Gmail get the placeholder `username@employee.radhikatraders.net` → no mail. Added a clear banner on the Employee dashboard ("No Gmail linked — emails OFF, ask admin") and an email-info line when linked. Admin Employees list already shows "⚠ No email".

## Attendance reminder cron was never scheduled — FIXED (Oct 2026)
- `.emergent/crons.yml` had `cron: "*/15 9-19 * * 1-6"` + `timezone: Asia/Kolkata`. Platform rule: non-UTC timezone requires a single minute & single hour (no */15, no ranges) → entry was REJECTED silently; pod still ran the old once-a-day `attendance-reminder` at 04:30 UTC. This is why check-in/check-out reminder mails were missing for employees.
- Fix: UTC schedule `*/15 3-13 * * 1-6` (= 08:30–19:15 IST, Mon–Sat), no timezone. Reconciled in preview (applied.hash converged, webhook-crons shows attendance-nudges). Backend gates by office hours, so extra fires are no-ops. Will sync to prod on next deploy.
- Verified live: POST /api/cron/attendance-nudges → 202, 1 reminder email sent (202 from email API) when employee had no check-in; employee dashboard shows "You have not checked in today" nudge with Check In now CTA; punch emails go to admin + employee's real Gmail.

## Employee KYC — profile photo upload (Oct 2026)
- Employee → My KYC now has a "Profile photo" card at the top using the shared AvatarUpload (gallery/camera pick → zoom & crop dialog → upload → PUT /profile). Same flow as customer Profile. `AvatarUpload` accepts `subtitle`; `public_user` now returns `employee_code`. Verified: crop dialog opens, Save updates card + sidebar avatar.
- Photo picker fix (Oct 2026): some phones (Vivo/Oppo) show only "Recent" for `accept="image/*"`. AvatarUpload now offers Gallery · Camera (capture=user) · **All files / folders** (input without accept → full file manager). ImageUpload (proofs/banners) also has an "All files" button. Non-image files are rejected client-side.

## Employee Leave Requests — DONE (Oct 2026, tests iteration_36 18/18 + UI pass)
- backend/leave_routes.py: POST/GET/DELETE /api/employee/leaves; GET /api/admin/leaves?status=; PATCH /api/admin/leaves/{id} {action: approve(paid:bool)|reject|set_paid|set_unpaid, note}. Collection `leave_requests` {employee_id, employee_name, employee_code, from_date, to_date, dates[], days, reason, leave_type, status pending|approved|rejected|cancelled, paid, admin_note, decided_by/at}.
- Approve → attendance rows (status=leave, leave_paid, source=leave_request, leave_request_id) per working day (Sundays skipped; real worked days not overwritten) → Salary Sheet paid_leave/unpaid_leave + per-day deduction automatic. set_paid/unpaid rewrites rows; reject/cancel deletes them.
- Emails: send_leave_request_email (admins) / send_leave_decision_email (employee), background.
- UI: components/attendance/MyLeaves.jsx (employee, on /employee/attendance), LeavesTab.jsx (admin tab "Leave Requests" with pending badge on /admin/attendance). Tests: backend/tests/test_leaves.py.

## Attendance glitches (Oct 2026)
- "Keep selfies (days)" showed 0 in prod: stored/invalid retention now sanitised on load (7–365 else 60); input shows placeholder 60 instead of 0.
- "GPS too weak (±500 m)": getLivePosition() now uses watchPosition for up to 12 s and keeps the best fix (early exit ≤40 m) — phones' coarse first fix no longer blocks check-in. Backend message explains laptops/PCs have no GPS → use phone or admin sets per-employee mode Normal.

## Salary calculation audit (Oct 2026) — verified correct
- Basis: per_day = monthly/30 (fixed). Paid day units: present/late/holiday/paid leave = 1, Sunday = 1 (paid weekly off), half day = 0.5 (auto half = minute-wise), short hours = worked/420, absent/unpaid leave/checkout-missing = 0; pre-joining days unpaid (not "absent"). Sunday worked = extra (minute-wise). Final = base + sunday extra + bonus + incentive − per_day×deduct_days − advance − manual − date deductions. Running month employee view = min(earned_to_date, final).
- Checked rahul.k Sep (joined 12 Sep: 11 pre-joining + 16 absent = 27 deduct → 1500 = 3 paid Sundays) and Oct (holiday 1 + Sunday 1 + half 0.5 + short 0.0002 = 2.5 paid; deduct 4.4998 → 2249.9) — all arithmetic matches.
- MySalary.jsx (employee): running-month breakdown now adds up (Earned till date = paid_days × per_day; attendance deduction moved to note). Open policy question for owner: Sundays are paid even in a week with zero attendance.

## Office timing / GPS radius / auto-close — verified (Oct 2026)
- Timing change (PUT /admin/attendance/settings) reflects instantly in employee panel (start/end/auto-close), late calc uses new start; validation: end ≥ start+7h, auto-close > end. Full Day stays 7h by design.
- GPS radius change (PUT /admin/attendance/policy) applies immediately to verify_location (250 m passes at 300, fails at 150). Mode normal/gps/gps_selfie + per-employee override.
- Auto-close: previously ran only lazily on page/API requests; now also runs inside the 15-min attendance-nudges cron, so sessions close within 15 min of the configured auto-close time even if nobody opens the app.

## Email rate-limit fix (Oct 2026) — root cause of "check-out mail not received"
- Logs showed the email provider returning **429 Too Many Requests** (~2 req/s limit). Each punch sends admin + employee mails back-to-back; several employees punching together → 429 → old code retried only 3× with 1.5 s gaps and silently dropped.
- Fix in email_service.send_email: global lock + 0.6 s spacing between sends, 5 retries with 2/4/8/12/16 s backoff, and every attempt logged to new `email_log` collection {to, subject, status sent|failed, error, email_id, attempts, created_at} (set_db(db) at startup). Burst test: 5 concurrent mails → 5 sent, 0 failures.
- Check-out reminder mails depend on the attendance-nudges cron, which was only registered correctly in today's deploy (see cron fix above).

## Reliability batch — emails + campaign status (Oct 2026, iteration_37 12/12 + UI pass)
- Campaign status PATCH now notifies at API level for every transition (new & old offers): in-app notification + email (first live → "New Campaign LIVE"; live-again/paused/closed → send_campaign_status_email) + broadcasts record; same-status call idempotent. Live→Pause→Live→Close→Live verified.
- Attendance punch / reminder email failures → activity_logs action `email_failed` (actor System); failed reminders are retried by the next 15-min cron run.
- Admin → Communication → **Email Log** (/admin/email-log, GET /api/admin/email-log) — every email with sent/failed, attempts, provider error; 24h stats; filters + search.
- AdminCampaigns status buttons: data-testids status-live/paused/closed-{slug}, disabled in flight, descriptive toasts, error toasts.
- Share fix (Oct 2026): ShareButtons appended the link at the very end of WhatsApp text, so "Apply using my link:" was empty and the URL landed after the WhatsApp number. Now the link stays inline where the caption puts it (WhatsApp); Telegram passes url separately with the inline link stripped from text. Applies to campaign share + Refer & Earn.

## Automatic email re-send queue (Oct 2026)
- email_service.send_email: if the provider is down / rate-limited after immediate retries (2–16 s), the mail (with html) is parked in `email_outbox` (status queued) and email_log shows status "queued". Permanent 4xx (bad address, rejected content) is logged "failed" and NOT retried.
- process_outbox() re-sends due items on the schedule 5 → 10 → 15 → 30 → 60 → 120 min (6 tries), then marks failed + activity_logs email_failed. Cron `email-retry` every 5 min (UTC */5) → POST /api/cron/email-retry (Bearer WEBHOOK_CRON_SECRET). Email Log page has a "Waiting to retry" stat + Queued filter.
- Simulated outage test: queued → cron → sent (attempts 1).
- Campaign buttons toggle (Oct 2026): clicking the active Pause button again → Live (resume, Play icon); active Close button again → Live (reopen, RotateCcw icon). Edit-form status change (PUT /campaigns/{id}) now also triggers announce_campaign_status (same emails/notifications as outside buttons). Verified: pause→resume→close→reopen via buttons + edit-form pause broadcast.

## ROOT CAUSE: "no email of any kind is going out" (Oct 7, 2026)
- Provider returned HTTP 429 {"code":"rate_limited","message":"email rate limit exceeded"} for EVERY send from ~12:21 UTC — a quota on the shared Emergent email key (shared by preview + production). Trigger: campaign-status broadcasts emailing ALL customers on every Pause/Live/Close (plus same-day testing) burned the quota; after that even single OTP/payout/attendance mails were refused. Not a code bug in individual mail paths.
- Permanent fixes: (1) campaign status/new-campaign emails now go ONLY to engaged customers (lead/click on that campaign; new campaign → active in last 60 days, cap 100) and are queued as low-priority "bulk" drained 6 per 5-min run with a 400/day soft cap — in-app notification still reaches everyone; (2) one-to-one mails send immediately and, on failure, retry via outbox; (3) outbox worker detects 429, pauses the drain 30 min and keeps mails up to 48 h; (4) Email Log shows a quota banner; (5) rule for agents: never run real-send bulk tests in preview — they consume production quota.

## Promotional emails DISABLED (June 2026, user request)
- Campaign Live/Pause/Close/New-campaign emails are OFF permanently (announce_campaign_status sends in-app notification only; broadcasts record channels=["in_app"], queued=0). Existing queued bulk mails were deleted from email_outbox.
- Still emailed (transactional): OTP (signup/login/forgot/reset/resend), withdrawal/payout, admin withdrawal alert, employee attendance/warning mails, welcome letter, reports. Admin manual Broadcast with "email" channel still works (admin's explicit choice).
- Quota note: Emergent Email Key has no published daily quota; 429s observed were burst/rate (~2 req/s). If guaranteed quota is needed → user's own Resend key (free 100/day, 3000/mo).

## Web Push Notifications (June 2026) — DONE, tested iteration_38
- VAPID keys in backend/.env (VAPID_PRIVATE_KEY/PUBLIC_KEY/SUBJECT), pywebpush. `push_service.py`: notify_one/notify_many replace ALL db.notifications.insert_* calls → every in-app notification also pushes to user's devices (push_subscriptions collection; dead endpoints auto-removed; push_log). Routes: GET /api/push/vapid-public-key, POST /api/push/subscribe|unsubscribe|test.
- New pushes: leave request → admins; leave decision → employee; employee KYC submit → admins; verify/reject → employee; attendance punch → admins + employee; attendance nudges → employee.
- sw.js (cache v9): push → showNotification (vibrate, badge) + postMessage to open tabs; notificationclick opens link. Frontend: lib/push.js (enable/disable, WebAudio sounds chime/bell/pop in localStorage, onPushMessage plays sound + refreshes bell), PushToggle.jsx inside NotificationBell panel; bell now visible for admin/employee/customer.
- Limits (told to user): app closed → OS default notification sound (browsers don't allow custom); app open → custom sound. iPhone needs Add to Home Screen (iOS 16.4+).
- PushPrompt.jsx (June 2026): modal shown in DashboardLayout right after login/unlock for all roles when push is supported & not yet enabled ("Turn on notifications — allow alerts to get more updates"). Role-specific bullet points; Allow → enablePush; Later → snooze 3 days (localStorage rt_push_prompt_<uid>); iOS Safari (non-standalone) shows Add-to-Home-Screen instructions. Hidden when permission denied. Verified via screenshot (headless has permission=denied, so Notification.permission was stubbed to 'default' for the check).
- Broadcast page renamed "Alerts & Broadcast" (June 2026): channel "App + Phone Alert 🔔" (default ON) + "Email (uses quota)" (default OFF); reach banner via GET /api/admin/push/reach {customers, with_push, devices}; broadcast doc stores push_reach; history shows "📱 N phone alert".
- Custom alert sound (June 2026): user-uploaded MP3 at frontend/public/sounds/alert.mp3 → default in-app push sound "RT Alert" (lib/push.js playFile via HTMLAudio, falls back to synth chime). Chime/Bell/Pop remain as options. sw.js v10 precaches /sounds/alert.mp3 and caches mp3/wav as static.
- Notification branding (June 2026): sw.js v11 uses monochrome /icons/badge-96.png (white RT silhouette) as status-bar badge. Chrome logo + URL header on Android only disappears when the customer installs the PWA (WebAPK) — then header shows app name "Radhika Traders" + RT icon.
- Install-first flow (June 2026): PushPrompt is 2-step on non-installed Android — Step 1 "Install the app" (one-tap via beforeinstallprompt, now captured globally in index.js — previously never captured because InstallPrompt component was unmounted, so one-tap install silently never worked) → Step 2 Allow notifications. PushToggle shows "Install the app to see the Radhika Traders logo on alerts" hint when push ON in browser. Branding on Android notifications requires WebAPK install (OS rule).
- Customer account-activity notifications (June 2026): added push+in-app for withdrawal status change (approved/paid/rejected/pending, only when status actually changes), account status (active/paused/disabled/closed), manual wallet credit (/admin/credit), double-payout reversal, admin login-email change, admin profile edit. Already existed: lead status, lead fund, wallet adjust, KYC verify/reject/update, bonuses, campaign status, broadcasts. Bell icons mapped for wallet/withdrawal/account/security/leave/attendance types.
- Employee notifications completed (June 2026): salary published → employee (type salary); admin attendance edit → employee; admin employee update (permissions/enable/disable/password reset) → employee (type account). Attendance nudges: push now independent of employee email (attendance_push_log dedupes once per kind per day; email retry logic unchanged). Verified via API; test salary publish reverted to unpublished.
- Sound persistence & closed-app sound (June 2026): selected sound now also saved server-side (users.push_sound via GET/PUT /api/push/prefs) and synced to localStorage on load → survives restart/reinstall/other devices. LIMITATION (confirmed via web research): Web Push cannot play custom sounds when app is closed/background on Android — OS default channel sound plays; only fix is user setting the sound on the app's Android notification channel. Built SoundSetupGuide dialog in PushToggle (Android only): download /sounds/alert.mp3 + 4-step instructions to set it as the channel sound.
- /join/:slug page (June 2026): replaced the dark site Footer with UserFlowSection (PublicLayout now takes optional `footer` prop; all other pages unchanged). Section = About this offer card (name, company, category, customer_benefit/description) + 5-step User Flow + 3 highlights + privacy note + © line. /api/join/{slug} additionally returns category + description (≤400 chars).
- Share poster fix (June 2026): /api/share/poster/{slug} WhatsApp line now shows the sharing partner's own mobile (+91 XXXXX XXXXX) for customers; falls back to company number only if partner has no 10-digit mobile or user is admin/employee.
- Referral-link speed (June 2026): (1) lead-form campaigns now share DIRECT `/join/{slug}?ref=` links (CampaignDetail, OfferBanners, poster QR) — removes the /api/go 302 hop; /api/join logs the click itself (skipped when `via=go`, which /api/go now appends, so old links don't double count). campaign_out exposes has_lead_form. (2) LeadForm is in the main bundle (no lazy chunk) and /api/join is fired at bundle boot via lib/joinPrefetch.js (cached promise) — API runs parallel to React boot. (3) /api/go and /api/join use asyncio.gather. Prod HTML TTFB (0.7–1.3s) is hosting-side.
- Splash min-hold removed on referral pages (June 2026): index.html splash had a forced 1.3s minimum + 0.55s fade on every page; on /join, /campaign, /offer-ended it now dismisses immediately with a 0.2s fade (branded splash unchanged elsewhere).
- Campaign logo rendering (June 2026): all logo tiles now object-contain on white with padding (CampaignCard, CampaignDetail hero, AdminCampaigns list, OfferBanners/AutoBannerList fallback, ImageUpload preview with fit="contain") — no more cropping. CampaignForm shows logo spec hint: square 512×512 PNG, ~15% margin, white/transparent bg, <300 KB. Poster already letterboxes logo on white 160×160.

## Attendance Notification Reliability Overhaul (June 2026) — tested on preview
ROOT CAUSES FOUND: (1) pushes were fired with bare asyncio.create_task (no reference) → Python could GC the task mid-flight → intermittent "push missed"; (2) auto-close notify also fire-and-forget; (3) nudge cron window 8:30–19:15 IST too narrow for admin-set timings; (4) reminder emails that got parked in outbox (429) were re-sent again by the next 15-min run → duplicates; (5) Emergent email provider returns HTTP 429 "email rate limit exceeded" even for a single probe with 0 sends today → emails get queued, not lost — provider quota is the real email blocker (recommend user's own Resend key).
FIXES: push_service.send_push now awaited everywhere, takes event_key (idempotent via push_events _id), logs per-device errors + reason ("no subscribed device…", "HTTP 410 expired") in push_log; fire() keeps task refs. notify_punch idempotent via attendance_events (_id punch:{eid}:{date}:{kind}) storing push results + per-email status. Nudges: awaited push with event_key nudge:…, reminder recorded when sent OR queued (email_service.is_permanent_failure()). crons.yml window now */15 1-18 UTC (7:00–23:45 IST). Admin UI: Email Log page → "Email & Push Delivery Log" with PushDeliveryLog (GET /api/admin/push-log, /api/admin/attendance-events).
- Re-enable alerts button (June 2026): PushStatusButton.jsx in DashboardLayout header (admin/employee/customer) — red pulsing "Turn on alerts" pill when push is off, rose "Alerts blocked" when denied; click dispatches `rt-open-push-prompt` which re-opens PushPrompt ignoring snooze. PushPrompt gained a "denied" step with unblock instructions (installed app vs browser) + "Check again" (reload). `rt-push-changed` event keeps header/bell in sync.
- Email queue policy (June 2026, user request): queued mails older than QUEUE_MAX_AGE_H=2h are EXPIRED (email_outbox status 'expired' + email_log 'expired'), never sent late; runs at every outbox drain AND at backend startup (expire_stale(0) → clears entire stale backlog on deploy, e.g. the 798 old campaign mails in prod). Admin button "Clear pending queue — do not send" on Email Log (POST /api/admin/email-outbox/expire-all). New mails still queue + retry normally while fresh. Filter/pill 'Expired' added.

## "Ask Radhika" AI Support Assistant (June 2026) — customer-only, DONE
- backend/assistant_routes.py: POST /api/assistant/chat (SSE stream, public, 40 msgs/hour/session), GET /api/assistant/history/{sid}. Model openai gpt-5.5 via emergentintegrations + EMERGENT_LLM_KEY (already in backend/.env). Knowledge = STATIC_FACTS (hand-written customer product facts) + live settings (min withdrawal, withdrawal days, bonuses, limits) + live campaigns public fields + support contact. NO DB/account access; system rules forbid admin/employee/personal data; unknown → "[SUPPORT]" token → frontend shows WhatsApp Contact Support button. History stored in assistant_messages (last 8 turns re-injected into system prompt).
- frontend/src/components/AssistantWidget.jsx mounted in App.js next to WhatsAppFloat; hidden on /admin*, /employee*, /rt-* and auth pages. Text + mic (webkitSpeechRecognition hi-IN) + voice reply (speechSynthesis, toggle persisted). Verified: refuses admin secrets/personal data/off-topic with support button; answers earning/withdrawal/KYC/live offers in Hinglish; multi-turn works; not shown on admin gateway.
- Assistant personal data (June 2026): renamed "Radhika Voice Assistant". Logged-in CUSTOMERS only: frontend sends JWT; backend verified_customer() validates token via get_current_user on EVERY request (identity never from chat text), then account_section() builds a per-user block (wallet via compute_wallet, last 5 withdrawals w/ UTR, KYC status/reason, lead counts + last 10 w/ masked customer names, referral count, month earnings) injected as "THIS CUSTOMER'S OWN ACCOUNT (verified by login)". No token/non-customer → section absent → assistant asks to log in. Verified: correct personal answers when logged in; refusal when logged out / asking about other users or admin.


## Update (Oct 2026) — Header Mic Button
- Customer dashboard header: round Mic button (data-testid=header-voice-assistant-btn) next to notification bell. Click → dispatches `rt-assistant-open` event {mic:true}; AssistantWidget opens and auto-starts SpeechRecognition.
- Files: DashboardLayout.jsx (button, customer-only), AssistantWidget.jsx (event listener, startMic/toggleMic split).
- Status: self-tested via screenshot (panel opens in Listening state). User verification pending.

## Update (Oct 2026) — User Unique ID Passing (Token Passing)
- Campaign fields: token_passing (bool, default false), token_param (default "user_id"). Toggle "User Unique ID Passing" ON/OFF in CampaignForm (create + edit), data-testid cf-token-passing / cf-token-param / cf-token-preview.
- Every lead gets backend token `RT-XXXXXXXX` (leads.token, unique index, old leads backfilled at startup).
- Redirect after lead form submit (POST /api/leads/{slug} -> redirect_url): ON + `{USER_ID}` placeholder in affiliate URL -> replaced in place (e.g. ..._398888_{USER_ID}); ON without placeholder -> appended as ?<token_param>=RT-...; OFF -> plain URL (placeholder stripped).
- Exports: /api/admin/leads/export csv+xlsx have "User Unique ID" column (2nd). Shown in Admin Leads table/detail, customer My Leads; admin lead search matches token.
- Tested: iteration_40.json (backend+frontend PASS).
- Trailing-char rule: if affiliate URL ends with `_` `-` `=` `/` `:` (e.g. HDFC Sky `..._398888_`), ID is appended directly at the end (no new param). Verified via live lead POST (ON -> ..._398888_RT-XXXX, OFF -> plain).

## Update (Oct 2026) — Signup Bonus Locked Wallet → Scratch Cards + Extra % Bonus
- Backend module /app/backend/rewards.py (router mounted in server.py as rewards_api). Settings in settings.app: extra_bonus_percent (5), scratch_enabled (true), scratch_mode fixed|range, scratch_amount (20), scratch_min/max.
- Signup Bonus now stays LOCKED (type=bonus,status=locked txn). Old "unlock all on first approved lead" REMOVED. Locked remaining = locked total − sum(scratch_cards status=scratched). compute_wallet returns bonus_total/bonus_released/bonus_locked.
- On lead → approved (admin PATCH /admin/leads/{id}): if partner has locked remaining > 0 and not duplicate: credit extra % of campaign.payout_amount (source lead_extra_bonus, XB-), issue scratch card (collection scratch_cards, unique active per lead, amount capped by remaining − outstanding cards). Idempotent on re-approval.
- Customer scratches (POST /scratch-cards/{id}/scratch, atomic issued→scratched): credit source scratch_reward (SC-) to main; locked decreases.
- Lead leaves approved: issued card → cancelled; scratched card → reversed + debit scratch_reward_reversal; extra bonus net → debit lead_extra_bonus_reversal. If main balance insufficient → pending_adjustments (open) auto-recovered on next credit (lead fund / scratch / extra) ; admin can Waive. Activity log action lead_rewards_reversed.
- Frontend: ScratchCards.jsx (customer dashboard, canvas scratch), BonusWalletCard shows remaining/released, RewardsSetting.jsx on Admin Dashboard (settings + Users/Cards/Bonus txns/Adjustments tabs).
- Verified by /app/backend/tests/sim_rewards_flow.py (approve→extra+card→scratch→reject reversal→re-approve→pending) + UI screenshots.

## Update (Oct 2026) — Admin-uploaded Share Posters
- Campaign field poster_url (CampaignForm "Share Poster" ImageUpload, cf-upload-poster). Settings refer_poster_url (Admin Dashboard "Refer & Earn Poster" card, ReferPosterSetting.jsx, refer-poster-upload). get_settings now also passes through reward settings keys (bug fix: previously filtered out).
- GET /api/share/poster/{slug} returns uploaded poster if set, else auto-generated (fallback per user choice). GET /api/share/refer-poster returns uploaded invite poster (404 if none).
- ShareButtons.jsx: when posterUrl provided → "With Poster | Normal Link" toggle; poster mode shares poster file + message via navigator.share (mobile), desktop fallback = download poster + copy message + open WhatsApp/Telegram. Used in CampaignDetail (detail-share-*) and ReferEarnCard (refer-share-*). Link preview (OG) intentionally NOT changed (user choice).
- Verified: upload → settings/campaign → poster endpoints return identical bytes; UI toggle + Share Kit shows uploaded poster. Test posters cleared afterwards.

## Update (Oct 2026) — Time-based greeting
- lib/greeting.js: timeGreeting() (IST: Morning 5-12, Afternoon 12-17, Evening 17-21, else Night) + emoji + capitalizeName. Used in CustomerDashboard & EmployeeDashboard header title (e.g. 'Good Afternoon, Harish ☀️'). Header h1 now text-xl on mobile.

## Update (Oct 2026) — Voice Assistant image upload (safe)
- AssistantWidget: paperclip → menu (Gallery / All files), client-side downscale to 1280px JPEG data URL, preview strip, image shown in user bubble. Login required for images.
- Backend assistant_routes.py: ChatIn.image_base64; _prepare_image (PIL validate JPG/PNG/WEBP, ≤6MB, downscale, in-memory only — never stored). Safety classifier (same gpt-5.5 via LlmChat.send_message, JSON safe/category) BEFORE answering. Unsafe → 422 + assistant_abuse record (no image), activity log action assistant_unsafe_image, push to all admins (link /admin/activity-logs); 3 strikes/24h → users.assistant_blocked_until (+24h) → 403 on images (text still works). Limits: 10 images/hour/user. IMAGE_RULES added to system prompt (mask sensitive numbers, refuse internal panels).
- Verified: 401 without login, 400 bad image, 200 safe screenshot answered correctly (balance read), 403 when blocked, text works while blocked. Playbook saved at /app/image_testing.md.

## Update (Oct 2026) — Website Visitor Analytics (anonymous) + daily email
- backend/visits.py: POST /api/visit (anonymous: sha256(random localStorage id), date IST, path counts, portal, hour, last_seen — no names/ips/user ids). GET /api/admin/visits/summary?start&end → today/yesterday/this_week/this_month/last_7/last_30, online_now (last 5 min), signups_today, series, top_pages, by_hour. POST /api/admin/visits/send-report (manual). POST /api/cron/visitor-report (WEBHOOK_CRON_SECRET, X-Webhook-Id dedupe via cron_runs, visit_reports prevents double send) → emails all admins the report for the day just ended.
- .emergent/crons.yml: visitor-report "0 0 * * *" Asia/Kolkata (12:00 AM IST).
- Frontend: VisitTracker.jsx (App.js, pings on every route change), VisitorStats.jsx on Admin Dashboard (Live badge, 30s poll, 4 stat cards, quick ranges, date filter, recharts area chart with Hindi day labels for ≤14 days, table, top pages, "Email report" button).
- Verified: pings 202, summary + filter, cron 401/202/dup, report email sent, UI screenshot OK.

## Update (Oct 2026) — Rewards fix per user feedback
- Scratch Card amount now = scratch_percent (default 5%) of the campaign payout, deducted from Locked Signup Bonus → Main Wallet (scratch_mode "percent" is default; fixed/range still available).
- Company-paid extra bonus is now OPTIONAL: extra_bonus_enabled default False (admin toggle rw-extra-toggle). No separate 5% credit unless turned ON.
- Total Earnings (customer wallet, admin customers list, admin wallets, admin dashboard KPI) now exclude reversal/adjustment debits (any debit txn with a `source`: scratch_reward_reversal, lead_extra_bonus_reversal, ADJ recoveries, admin_adjust deduct). Withdrawal-paid debits (no source) do not reduce earnings.
- Verified by tests/sim_rewards_pct.py (approve → ₹25 card for ₹500 payout, no extra; scratch; reject → earnings/locked restored; extra ON path; admin customers earnings match).

## Update (Oct 2026) — Less scrolling: collapsible sections
- components/Collapsible.jsx (remembers open/closed per id in localStorage, Show/Hide chevron).
- Admin Dashboard: "Settings & Bonus Controls" (7 panels) collapsed by default; "Website Visitors (Live)" collapsible (default open). RewardsSetting records table hidden until "Show records"/tab click; max-h-80 scroll with sticky header.
- Customer Dashboard: Refer & Earn card collapsed by default (Show to expand); Scratch Cards section auto-expands when new cards exist, otherwise Show/Hide toggle.

## Update (Oct 2026) — Extra bonus as its own Scratch Card
- scratch_cards.kind: "bonus" (from locked Signup Bonus, % of payout default 5%) | "extra" (company-paid festival bonus). Unique index now (lead_id, kind) partial active; old cards backfilled kind=bonus.
- Settings: extra_bonus_enabled (default OFF), extra_bonus_mode fixed|percent, extra_bonus_amount (₹10 default), extra_bonus_percent. When ON, each approved lead issues a separate EXTRA card; scratching credits lead_extra_bonus (XB-) to Main Wallet without touching locked balance. OFF → only bonus card.
- Reversal: extra card scratched → card marked reversed, money reversed once via lead_extra_bonus net (fixed double-reversal bug). Verified by tests/sim_rewards_extra_card.py.
- UI: RewardsSetting extra block has ON/OFF + mode + amount; cards table shows Type; customer card shows pink EXTRA badge.

## Update (Oct 2026) — Poster cache bug + Assistant button + T&C line
- BUG FIXED: Admin poster remove/change not reflecting on customer panel. Root cause: `/api/share/refer-poster` and `/api/share/poster/{slug}` sent `Cache-Control: private, max-age=3600` → browser served 1-hour-old image. Now `no-store` (server.py). Verified via curl: set → 200, remove → 404 instantly.
- Assistant floating button: compact 48px round icon (no text label), stacked above WhatsApp float, label shown as hover tooltip on desktop (AssistantWidget.jsx).
- "_*T&C apply_" line appended to all share messages: Refer & Earn invite (ReferEarnCard.jsx), campaign apply message (CampaignDetail.jsx), ShareKit captions Hindi/English/Short (ShareKit.jsx).
- Production redeploy triggered (dual scratch cards build). Fixes above need another redeploy.
- Note: live site Scratch Card setting may still be "Fixed ₹0" — admin must switch to "% of campaign payout = 5" after deploy.

## Global Search (Oct 2026) — DONE, tested iteration_42 + backend pytest tests/test_global_search.py (15/15)
- Backend `search_routes.py`: GET /api/search?q=&group=&skip=&limit= — role-scoped server-side. Customer: own campaigns/leads/transactions/withdrawals/reports only. Admin: customers, employees, campaigns, leads, withdrawals, transactions, reports. Employee: same as admin but each group gated by has_perm(module) (clients/campaigns/leads/withdrawals/payments/reports); employees group admin-only. Numeric q also matches amount/payout. No PII (password/otp/bank/kyc) in projections. Indexes added: users.name, leads.lead_id/mobile/customer_name, transactions.ref_id, withdrawals.user_mobile, campaigns.offer_name.
- Frontend `components/GlobalSearch.jsx` (portal overlay, Ctrl/⌘+K, 300ms debounce, min 2 chars, loading/empty/error, clear, recent searches in localStorage, arrow/Enter nav, "Show all N" per group). Mounted in DashboardLayout header (desktop lg+) and mobile top bar (compact).
- Deep links: /admin/customers?q=, /admin/leads?search=, /admin/wallets?q= (show=all), /admin/withdrawals?highlight=, /admin/employees?highlight=, /admin/campaigns?edit=, /admin/reports?highlight=, /app/my-leads?q=, /app/wallet?highlight=, /app/withdrawals?highlight=, /campaign/:slug.
- Fix: PortalSync in App.js now lets employees (employee gate) open /admin/* pages (previously 404 for sidebar links too).
- Test credentials: App Lock PINs — customer 2468, admin & employee 2580.
- Voice search (Oct 2026): mic button (data-testid gs-mic) inside the global search box — Web Speech API (hi-IN), interim results fill the input live, spoken digits joined (e.g. "99999 99999" → 9999999999), listening banner gs-listening, graceful errors (unsupported browser / mic denied). Verified via fake SpeechRecognition in Playwright.

## Customer panel Hindi/English toggle + voice-search language fix (Oct 2026)
- Fix: voice search now listens in English (`en-IN`) by default; switches to `hi-IN` when customer picks Hindi.
- `lib/i18n.js`: tiny dictionary-based i18n (`useT()`, `useLang()`, `setLang()`), key = English string, Devanagari values, fallback = English. Persisted in localStorage `rt-lang`, broadcast via `rt:lang` event.
- `components/LangToggle.jsx` (data-testid lang-toggle / lang-toggle-mobile) shown ONLY for customers in DashboardLayout header + mobile top bar.
- Translated: sidebar nav, greeting, Dashboard (stats, referral card, Refer & Earn collapsible, campaigns heading), Wallet, Bonus Wallet card, Withdrawals, My Leads, Statements, search placeholder/empty text. Admin-entered content (campaign names, notes, notifications) stays as written. Not yet translated: Profile & KYC, Campaigns list page, Reports, Welcome Letter, ReferEarnCard inner text, ScratchCards.

## In-panel Back Arrow (Oct 2026) — all 3 panels
- `lib/navStack.js`: own in-app history stack in sessionStorage (`rt-nav-stack`); each page recorded once (redirects/replace collapse), so Back goes EXACTLY one page; falls back to panel home (/admin, /employee, /app/dashboard).
- `DashboardLayout`: ArrowLeft button (data-testid page-back-btn) left of the page title on every inner page; hidden on each panel's dashboard home. Verified: my-leads → withdrawals → wallet → dashboard (one step each); fresh tab → dashboard.
- Mobile header fix (Oct 2026): brand name forced to one line (Logo whitespace-nowrap), top bar now only Search / Dark mode / Menu (same as Admin); customer Language toggle moved into the mobile drawer ("Language / भाषा" row above Logout). Desktop header unchanged (toggle still next to Dark mode).
- LangToggle redesigned (Oct 2026) as a segmented pill "EN | हिंदी" — both options always visible, active one red (data-testid lang-en / lang-hi).

## Production 520 on signup (Oct 2026) — RCA + hardening
- RCA (deployer debug): OTP emails failing with HTTP 402 "Insufficient credits" on Emergent email integration → register/resend/forgot/reset returned 502 → Cloudflare shows red 520 banner. Pods healthy (0 restarts, no OOM, tier_0 250m/512Mi x2). No tier upgrade needed for this; the "85% usage" email is a separate advisory.
- USER ACTION: top up Emergent credits / enable auto top-up (Profile → Manage plan → Universal Key → Add Balance).
- Code: `email_service.otp_unavailable()` → clean 503 JSON (+Retry-After) with a credits-specific message when last failure is 402; used in server.py (signup, resend-otp, login email-change OTP), password_reset.py, app_lock_routes.py. 503 passes through Cloudflare (502 does not).
- Universal Key AI features: Voice Assistant chat, Vision image Q&A, NSFW safety check (all GPT-5.5 in assistant_routes.py); object storage auth also uses the key.

## Customer Data Date-wise Export (Nov 2026) — Admin → Customers
- Backend `GET /api/admin/customers/export?period=today|yesterday|month|year|custom&month=YYYY-MM&year=YYYY&date_from&date_to&format=excel|csv&include_deleted` (perm clients:view). IST day bounds → UTC ISO compare on users.created_at. Columns: Sr No, Name, Mobile, Email, Referral Code, Referred By, Registered On (IST), KYC Status, Account Status, Wallet Balance, Total Earnings, Total Withdrawn, Pending Withdrawal, Customer ID. No PAN/bank/password. Header X-Row-Count; activity log `customers_export`. Extracted `_customers_with_wallet(users)` helper (shared with list_customers).
- Frontend `components/CustomerExportDialog.jsx` ("Download Data" button, data-testids customers-export-btn, export-period-*, export-month, export-year, export-from/to, export-excel-btn, export-csv-btn). Honors "Show deleted" checkbox.
- Verified via curl (all 5 periods, both formats, empty periods → 0 rows file) and Playwright downloads.

## RAM/CPU optimization for Starter plan (Nov 2026) — no data changes
- Lazy imports: webauthn (app_lock_routes `_wa()`), pywebpush (push_service `_deliver`), Pillow+qrcode (share_kit `_pil()`), PIL+emergentintegrations (assistant_routes), pandas removed from exports entirely → `xlsx_util.xlsx_bytes()` (openpyxl only) used by leads/customers/attendance/salary/statement exports.
- Startup: index creation + one-time backfills now run once per `SCHEMA_VERSION` (marker `db.meta {_id:"schema"}`) via `_ensure_schema()`; admin seed split into `_seed_admin()`. Bump SCHEMA_VERSION when adding indexes.
- Poster/QR: `qr_png` lru_cache(128), `_font` lru_cache; generated campaign posters cached in-memory (40 entries) keyed by ETag; `/share/poster/{slug}` and `/share/refer-poster` return ETag + `private, no-cache` → browser revalidates (304) so admin poster changes still show instantly.
- Frontend polling: useLivePoll default 20s→60s, Withdrawals 15s→60s, NotificationBell 30s→60s, ShutdownGate 45s→120s, VisitorStats 30s→60s (focus/visibility refresh retained).
- Measured (preview worker): baseline 77 MB (was ~116 MB + 266 MB after exports); after exports+poster 104 MB (was 266 MB). Import-time: no heavy module loaded (was pandas/PIL/webauthn/pywebpush eager).
- Data verified intact: users 9, leads 14, transactions 146, withdrawals 35, campaigns 45, scratch_cards 19.
- Homepage slider cleanup (Nov 2026, OfferBanners.jsx): removed LIVE badge, title/subtitle overlay, campaign-type / "Tap to apply" / benefit chips from image slides; image shown object-contain over a blurred copy (no black bars, no cropping). Generated (no-image) slide simplified to logo + title + company + "Earn ₹X". Arrows minimal (dark translucent, desktop hover-only), centered small dots. Aspect: 16/9 mobile, 21/9 tablet, 3/1 desktop. Click link unchanged.

## Automatic Festival Theme System + Diwali (Nov 2026) — DONE in preview, awaiting user's deploy approval
- Backend `festivals.py`: collection `festival_themes` (seeded idempotently from SEED: diwali, holi, navratri, ganesh (Chaturthi→Anant Chaturdashi, 10 days), janmashtami, shivratri, christmas (24–25 Dec), rakhi, independence, republic, newyear, sankranti — NO Muslim festivals by owner instruction). Nov 2026: user chose to add Ganesh/Janmashtami/Shivratri/Christmas; dates verified via Drik Panchang 2025–2035; ensure_seed auto-inserts new keys ($setOnInsert) without touching existing admin toggles. Lunar dates pre-computed (Drik Panchang) 2025–2035; fixed-date ones computed yearly. `GET /api/festival/active` (public, 10-min in-memory cache; admins bypass cache & see `preview` themes), `GET/PUT /api/admin/festivals[/{key}]` (enabled, priority, force_active (exclusive), preview, per-year override, headlines), `DELETE .../override/{year}`. Priority rule: force_active > highest priority > earliest start. Pure date compare, no cron/background job, no new libraries.
## Stories Feature (Nov 2026)
- Nov 2026 (user bugs on prod): (1) "Story not found" on Save — edit form now handles 404 gracefully (closes form, refreshes list, Hinglish message) and `load()` clears `editing` if the story vanished; (2) Edit button "not working" was form opening off-screen → `startEdit` scrolls to form + toast; (3) media picker `accept="*/*"` so Android offers Gallery/Files/Drive, type inferred from extension when browser gives none; (4) Text story **font** option (`lib/storyFonts.js`: display/clean/serif/hindi/impact/cursive/mono — system fonts, no downloads) with live preview in form; stored as `font`, rendered in viewer + admin card.
- Nov 2026 (user): Withdrawals export — GET /api/admin/withdrawals/export?format=csv|excel|pdf + same filter params (status/from_date/to_date/q) via shared `_withdrawal_filter()`; columns: Request ID, Date (IST), Customer, Email, Customer ID (referral_code lookup), Amount, Method, Payout Details, Status, UTR, Admin Note, Updated. PDF = landscape A4 reportlab with period/status/summary header (lazy imports). Header X-Row-Count. UI: PDF/Excel/CSV buttons on AdminWithdrawals (wd-export-*), respects current tab + filter.
- Nov 2026 (user): Withdrawal Requests date filter — GET /api/admin/withdrawals now accepts `from_date`/`to_date` (YYYY-MM-DD, IST calendar days → UTC ISO range on created_at), `q` (name/email/UTR/Request ID "WD-xxxxxxxx" via $toString _id regex); paged response includes `summary` {total, amount, pending, approved, paid, rejected} computed over date+search (all statuses). Read-only. Frontend: reusable `components/DateFilterBar.jsx` (quick chips Today/Yesterday/Last 7 Days/This Month/Last Month/Custom, from/to inputs, search, Reset) + summary tiles (clickable → status tab) on AdminWithdrawals; rows show WD-id.
- Nov 2026 (user): cracker SOUND on Dussehra + New Year too. `CrackerMotif` in FestivalMotif.jsx wraps the festival motif as the tap target whenever `fest.fireworks` is true and it is not Diwali (diya stays Diwali-only): tap → enableSound + burst + 3 extra rockets; `festival-sound-toggle` shows "पटाखे चलाने के लिए tap करें" / "पटाखों की आवाज़ चालू". Sound never auto-starts.
- Nov 2026 (user): Story publish → bell notification. `announce_story()` in server.py (passed as `announce=` to stories router) sends in-app notification (type "story", link `/app/dashboard?story=<id>`) + web push via push_service.notify_many to all active customers on manual story create (active) and republish; campaign auto-stories skip it (campaign-live notice already exists). StoriesBar opens the deep-linked story from `?story=` and strips the param.
- Nov 2026: iteration_44 passed (18/18 backend + full frontend). Post-test fixes: unique partial index `uniq_campaign_story`, sync throttled to 60s (forced on admin list + campaign status change hook in server.py), customer feed filters expiry/campaign_live in Mongo, crons.yml bearer header added, viewer pause keeps progress, Escape closes viewers dialog, `left()` uses floor.
- Backend `stories_routes.py`: collections `stories` (kind manual|campaign; campaign stories are upserted per live campaign by `sync_campaign_stories()` — title/caption/media resolved from the campaign at read time, no media duplication; hidden when campaign not live; fresh published_at when campaign goes live again), `story_views` (one doc per story+user, `count`, `viewed_at`, unique index). Expiry = published_at + 24h when `auto_expire` (backend-validated in GET /stories and POST view). Upload POST /api/admin/stories/upload → images re-encoded to WebP ≤1080×1920 (lazy PIL), videos MP4/WEBM ≤20MB (client checks ≤30s). Views dedup 30s. Viewers endpoint paginated + name search; mobile only for role=admin. Delete removes views + media (storage DELETE + db.files is_deleted). Cron `stories-cleanup` (3:15 IST) deletes media of auto-expired manual stories after 7-day grace (republish possible before). Permission: campaigns edit (manage) / view (list, viewers).
- Frontend: `StoriesBar` (customer dashboard top, gradient ring unseen / grey seen), `StoryViewer` (portal, progress bars, tap zones, pause, CTA → campaign), `StoryViewersDialog`, `pages/admin/AdminStories.jsx` (/admin/stories; nav "Stories" under Campaigns).
- Decisions (user said "start" → defaults): video 20MB/30s; all currently-live campaigns get stories immediately; employees with campaigns-edit can manage; 7-day media grace.

- Nov 2026 (user): Assistant knowledge — STATIC_FACTS now has ABOUT THE COMPANY (owner/founder Harish Bhati, since 15 Jun 2023, Agar MP address, tagline), MISSION, VISION, VALUES (derived from About/Footer/Contact pages); SCOPE allows company questions. `forSpeech()` hardened (Emoji_Presentation, surrogates, symbol blocks, text emoticons like :) ).
- Nov 2026 (user): AI Voice Assistant updates — (1) female voice preference: `pickVoice()` ranks hi-IN/en-IN voices by FEMALE_HINTS (Google हिन्दी, Swara, Neerja, Heera, Lekha, Veena, Samantha…) and excludes MALE_HINTS (Ravi, Rishi, Prabhat, Madhur, Hemant…); rate 0.95, pitch 1.08; voices loaded via `voiceschanged`. (2) `forSpeech()` strips emoji/pictographs/decorative symbols from TTS text only (screen text untouched). (3) Fresh chat per page load: session id is module-memory only (no localStorage), old `rt_assistant_sid` key removed, history endpoint no longer called on open; backend adds per-IP hourly cap (3×MAX_PER_HOUR) since sessions rotate. (4) Support WhatsApp button + backend KNOWLEDGE use `whatsapp_number` (fallback support_mobile), knowledge() refreshes contact cache (60s). Voice quality itself depends on device/browser TTS voices (Web Speech API) — no server TTS added.
- Nov 2026 (user): Refer & Earn section header redesigned — `components/ReferEarnSection.jsx` replaces generic Collapsible on customer dashboard: gold gradient card, dark icon w/ gift badge, subline "Earn ₹{referral_bonus} per Eligible Referral + ₹{signup_bonus} Signup Bonus" (live from /settings/public; uses dedicated partner rate from /my-referrals if set; signup part hidden when bonus disabled), "Show/Hide" pill; expanded view adds "You get / Friend gets" highlight tiles above ReferEarnCard. Same localStorage key `rt_collapse_cust-refer`. Hindi strings added to i18n.
- Nov 2026 (user): fireworks also on Dussehra. Backend `_public` now returns `fireworks` flag: True for diwali/newyear always, and for navratri ONLY on its last day (= Dussehra/Vijayadashami; window end dates are Dussehra); wish becomes "शुभ विजयादशमी" that day. Frontend uses `fest.fireworks` (not a hardcoded set).
- Nov 2026: Interactive Diwali Fireworks — `components/Fireworks.jsx` (single canvas, DPR≤1.5, particle cap 420, pauses when hidden/off-screen, reduced-motion → none; zone="hero" keeps bursts right/top away from text, zone="any" for fixed dashboard background behind z-[1] content) shown for diwali+newyear on homepage hero, customer DashboardLayout (fixed) and dash hero card. `lib/fireworksSound.js` synthesises crackers via Web Audio (thump+noise+pops), ONLY enabled after Diya click (never autoplay); diya click = light + sound on + 3 extra bursts; `festival-sound-toggle` mutes (fireworks keep running).
- Nov 2026: iteration_43 passed (festival dashboard, motifs, force/preview, mobile). Follow-up contrast fixes added for emerald-900/violet/rose/sky/amber-100 under fest-dash; dash hero now side-by-side (motif scaled .62 on mobile, ~216px tall).
- Nov 2026 (user): "changes should reflect instantly on refresh, inside & outside; diya ONLY on Diwali, other festivals get their own motif". Done: `lib/festival.js` → no sessionStorage, 20s in-memory dedupe only, refetch on focus/visibility; backend `/festival/active` CACHE_TTL 600→30s + `Cache-Control: no-store`. New `components/FestivalMotif.jsx` (CSS-only motifs: Holi gulal+pichkari, tricolor waving flag (Independence/Republic), kites (Sankranti), Xmas tree, fireworks (New Year), rakhi, dandiya (Navratri), ॐ (Ganesh), peacock+flute (Janmashtami), trishul+moon (Shivratri)); Diya component is used only when fest.key==="diwali". Multicolour string bulbs for holi/independence/republic/christmas via [data-festival] CSS.
- Nov 2026: Customer Dashboard festival skin — DashboardLayout adds `.fest-dash` + CSS vars for customers when a festival is active (scoped overrides in festival.css beat `.dark`), `FestivalDashHero` (wish + customer first name + greeting + motif) and `FestivalCampaigns` ("{Festival} Special Campaigns" — same live campaigns from /campaigns, no extra bonus). Backend `_public` returns `wish` (per-festival short wish, fallback to SEED).
- Nov 2026 fix (user: "Force/Preview not working, switch lags"): AdminFestivals now (a) renders Preview INLINE inside the festival card + auto-scrolls to it (earlier it rendered at page top → invisible on mobile for lower cards), (b) optimistic UI for Switch/Force/Priority (instant flip, server reload after), (c) headline/priority inputs save on blur/Enter instead of every keystroke (was PUT per keystroke → lag), (d) FORCED note with "Website देखें" link + clearer toasts. `lib/festival.js` client cache TTL 10→2 min + refetch on tab visible so Force reflects on home within ≤2 min on other tabs/devices (same tab immediate).
- Frontend: `lib/festival.js` (useFestival, session cache 2 min), `components/FestivalTheme.jsx` (FestivalHero w/ CSS lights+bulbs, interactive Diya w/ localStorage memory + greeting, FestiveStrip), `styles/festival.css` (transform/opacity only, prefers-reduced-motion). Home.jsx swaps hero when active; FestiveStrip on PublicLayout + customer DashboardLayout. Admin page `/admin/festivals` (AdminFestivals.jsx) with Preview pane, toggles, priority, force, per-year date edit/reset.
- Verified: Diwali active 6–10 Nov 2026 (today 8 Nov), diya click → wish, persisted; disable → public null; re-enable → back; override + reset; campaigns API untouched; worker RSS unchanged (~77–104 MB).

## 2026-06 — Story Reactions (❤️ / 🔥)
- Collection `story_reactions` {story_id, user_id, emoji heart|fire, reacted_at, user_name}, unique (story_id,user_id) → one reaction per customer per story (switchable; same tap again removes).
- API: POST /api/stories/{id}/react {emoji: "heart"|"fire"|null} (customers only, 403 others, 400 invalid, 404 expired/inactive). GET /api/stories returns `my_reaction`. Admin: /admin/stories items + /admin/stories/{id}/viewers return `hearts`/`fires`; each viewer row has `reaction`. Reactions deleted with story.
- UI: StoryViewer.jsx `Reactions` (story-react-heart / story-react-fire, aria-pressed, pop animation, vibrate). AdminStories card chips story-hearts-{id} / story-fires-{id}; StoryViewersDialog chips viewers-hearts / viewers-fires + per-row viewer-reaction-{uid}. Customers do NOT see counts (admin only, per user default).
- Verified via curl (react/switch/remove/invalid/403) + UI screenshots (customer viewer + admin card/dialog).

## 2026-06 — Story video: 50 MB pick + client-side auto-compress
- `lib/videoCompress.js`: `videoDuration(file)` (handles Infinity-duration WebM via seek trick), `canCompressVideo()`, `compressVideo(file,{onProgress})` — canvas.captureStream + MediaRecorder re-encode to ≤720×1280, 1.5 Mbps video / 96 kbps audio (audio via video.captureStream when supported). Runs entirely in admin's browser → ZERO server RAM/CPU; server limit stays 20 MB.
- AdminStories MediaUpload: videos up to 50 MB accepted (30 sec max unchanged); >20 MB → "Compressing… N%" (story-upload-stage) then upload; toast shows before→after size. Unsupported browser / still >20 MB → clear error.
- Verified in headless Chromium: 25.2 MB 1080×1920 webm → 3.3 MB uploaded, preview rendered.

## 2026-06 — Story video playback fix + WhatsApp-style ring previews
- ROOT CAUSE (black video on Android): `GET /api/files/{path}` returned the whole object with no HTTP Range support → mobile Chrome video player stalls. Fix: `_cached_media()` streams object to disk cache `/tmp/rt_media_cache` (400 MB LRU, no RAM spike) and `serve_file` now honours `Range` (206 + Content-Range + Accept-Ranges, 416 on bad range) with `Cache-Control: public, immutable` (uuid paths). `storage_service.stream_object()` added.
- StoryViewer: handles Infinity-duration WebM (seek trick), autoplay-blocked fallback (mutes + "Tap for sound" + header mute toggle `story-mute`), loading spinner / error overlay instead of black (`story-video-loading` / `story-video-error`), `poster` from thumb.
- Stories ring previews: videos show a real frame — `videoThumbnail()` (lib/videoCompress.js) captures a 320px JPEG at upload, stored as `thumb_url/thumb_path` (StoryIn/StoryPatch, deleted with media); old videos fall back to `<video preload=metadata>` frame; text stories show bg colour + title in chosen font; play badge `story-video-badge-{id}`. Ring 62px.
- Verified: curl Range tests (200/206/suffix/416), customer viewer plays 720x1280 webm (t advancing, duration resolved 7.17s, progress 47%), admin upload → thumb_url saved.

## 2026-06 — SEO visibility + staff-panel noindex
- `public/robots.txt` (Allow /, Disallow /api/ + private customer pages, Sitemap link) and `public/sitemap.xml` (home, campaigns, services, about, partners, contact, app/login, app/signup, terms). Admin/employee URLs intentionally NOT in robots Disallow so Googlebot can read the noindex and drop them.
- `components/RouteSeo.jsx` (mounted in App.js inside BrowserRouter): per-route title/description/canonical for public pages; `noindex, nofollow` + neutral title for /admin*, /employee*, gate links (/rt-control-hb27, /rt-team-9k4e), /app/* account pages, /maintenance, /offer-ended.
- Backend middleware adds `X-Robots-Tag: noindex, nofollow` on all /api responses. Server-side JWT auth/RBAC already enforced (admin endpoints 401 without token).
- Needs Re-publish + Search Console: submit sitemap, Removals → temporary removal of /admin/login, /employee/login, gate URLs, then URL Inspection → Request indexing so Google sees noindex.

## 2026-06 — Admin 2-Step Verification (email OTP + trusted devices)
- /auth/login (portal=admin): after password OK, unless `X-Trusted-Device` header matches a valid `admin_trusted_devices` row → sends 6-digit OTP (purpose admin_2fa, sha256 hashed, 5 min, 5 wrong tries then discarded, resend throttle 45s) and returns `{two_factor_required:true}`. Customers/employees unaffected.
- POST /auth/login/verify-2fa {email,password,code,remember_device} → token (+ `trusted_device` 32-byte token, 30 days, hash stored). POST /auth/login/resend-2fa. GET/DELETE /admin/security/trusted-devices/{id|all}. Security log events: 2fa_challenge, 2fa_verified, 2fa_failed_locked, trusted_device(s)_revoked.
- Frontend: `AdminTwoFactorStep.jsx` (code input, trust checkbox default ON, resend cooldown), `TrustedDevices.jsx` panel on /admin/security; token in localStorage `rt_admin_trusted_device`, sent via api.js interceptor.
- Verified via curl (challenge, wrong code, success+trust, reuse blocked, trusted-header skip, revoke-all) + browser (2FA screen → login → panel shows "This device"). Test bypass documented in test_credentials.md.

## 2026-06 — Toast position fix
- Toasts (sonner) moved from top-right to bottom-center on ≥768px (top-center on mobile) so "Lead updated" etc. never cover a modal's X close button (App.js Toaster).

## 2026-06 — Mobile search box full width
- Admin Customers / Campaigns / Wallets / Email Log search inputs take the full row on mobile (`basis-full sm:basis-auto …`), desktop layout unchanged.

## 2026-06 — Permanent de-indexing hardening (staff panels)
- Secret staff entry slugs moved OUT of the frontend bundle into DB (`staff_gates` doc `_id:"gates"` {admin, employee, rotated_at}; module `backend/staff_gates.py`, loaded at startup, auto-generated as `rt-<10hex>`). Old slugs rt-control-hb27 / rt-team-9k4e are gone everywhere (code, index.html manifest script, emails) and now render the 404 page.
- API: GET /api/gate/{slug} (public; 404 for unknown slug or bot UA) → {portal}; GET /api/admin/security/gates; POST /api/admin/security/gates/rotate (logs `staff_links_rotated`). Email deep links (withdrawal alert, salary, attendance, leave) use `staff_gates.link()`.
- Frontend: catch-all route `*` → `GateOrNotFound` (GateEntry.jsx): single-segment path asks /api/gate, valid → grantGate + redirect to /admin|/employee login; else `NotFoundPage` (title "Page not found | Radhika Traders", visible 404 text, noindex). PortalSync shows NotFoundPage for bots (isBot UA regex) and for ungated devices; `?source=pwa` no longer bypasses the gate (only real standalone display). RouteSeo: unknown paths default to noindex + "Page not found".
- Admin Security → `HiddenLinksCard` (fetches links, Copy, **Rotate links** button). Installed PWAs & already-unlocked devices keep working after rotation.
- Verified in preview: old slugs/admin/employee login/random path → 404 + noindex; Googlebot/headless UA → 404 even on valid slug; real UA valid slug → unlock → 2FA login → Security card shows slug; rotate → old slug 404, session still unlocked.

## 2026-06 — Employee 2-Step Verification
- Shared module `backend/two_factor.py` (trusted_ok / send_otp / verify_code / issue_trusted / mask_email; same `admin_trusted_devices` + `otp_codes` purpose admin_2fa). Employee login (`employee_routes.py`): after password → unless trusted device → OTP to employee's real email, or to the Super Admin's email when the employee only has the placeholder `@employee.radhikatraders.net` address (`via_admin: true`, admin relays code). Endpoints: POST /auth/employee/login → {two_factor_required, sent_to (masked), via_admin}; POST /auth/employee/login/verify-2fa {username,password,code,remember_device}; POST /auth/employee/login/resend-2fa. Activity log: employee_2fa_challenge, employee_2fa_failed_locked.
- Frontend: `AdminTwoFactorStep` generalised (credentials/sentTo/viaAdmin/verifyUrl/resendUrl); EmployeeLogin shows step 2. Verified via curl (challenge, wrong, success+trust, trusted skip, bad password 401) + browser.

## 2026-06 — Secret link opening made robust
- GateOrNotFound: spinner while checking (`gate-checking`); network error/timeout (interceptor sets status 0) → auto-retry ×2 then "Connection problem / Try again" card (`gate-offline`, `gate-retry`) with in-app-browser tip — never a false 404. Trailing punctuation copied from chat (`.,;:!?)`) stripped from the slug. Real 404 only when the server says the slug is unknown.

## 2026-06 — Story video buffering + back button + perf
- Perf check (prod): main bundle 160 KB gz, TTFB ~0.4 s, 49 lazy routes — site itself fast; the pain was video delivery.
- Video delivery: `storage_service.cache_object()/is_cached()` (moved from server.py); `stories_routes.warm_media()` pre-downloads video media into the disk cache in the background on publish and whenever a customer loads /stories → first viewer no longer waits for storage. StoryViewer prefetches the next video story (`story-prefetch-video`, hidden preload=auto).
- Upload: compress when > 8 MB OR bitrate > 2.5 Mbps (was only > 20 MB); 1.2 Mbps target; MediaRecorder MIME preference MP4/H.264 → WebM VP8 → VP9 for broad hardware decode (iPhone-safe when Android Chrome supports mp4 recording).
- Back button: StoriesBar pushes a history entry when a story opens; popstate closes the viewer; X/Esc call history.back() so the dashboard stays. Verified at 390px Android UA (go_back → viewer closed, still /app/dashboard).

## 2026-06 — Story video duration raised to 60 sec
- Admin upload accepts videos up to 60 sec (was 30), still ≤50 MB pick / ≤20 MB after client-side compression (60 s @ ~1.3 Mbps ≈ 10 MB). Server MAX_VIDEO unchanged.

## 2026-06 — Dashboard API de-dup + in-app campaign detail
- api.js adapter: non-cacheable GETs (auth/me, notifications…) now de-duplicate identical in-flight requests; telemetry POSTs (story view/react, visit, push, notifications/read, assistant) no longer wipe the GET cache. Customer dashboard: 26 → 20 API calls, 0 duplicates.
- CampaignDetail: logged-in customers get the page inside `DashboardLayout` (customerNav, hamburger drawer: Dashboard/Campaigns/My Leads/Wallet…) instead of the public Navbar/Footer; back link → /app/my-campaigns. Public visitors unchanged.

## 2026-06 — Story CTA fix
- Bug: after the back-button change, "Open Campaign/Learn More" called onClose() → history.back() then nav(link); the async popstate undid the navigation. Fix: StoryViewer `onNavigate` (drops viewer without history.back) + `nav(link, {replace:true})`; external links open in new tab without closing logic.

## 2026-06 — Faster app open + instant fingerprint prompt
- AppLockGate remembers the per-user biometric flag (`localStorage rt_bio_<uid>`) → lock screen renders immediately and `tryBio()` fires as soon as `bio` is truthy (effect now depends on [bio]); /app-lock/status still refreshes in the background and handles locked_until.
- sw.js v12: navigations serve the cached app shell instantly (stale-while-revalidate) instead of network-first with 4 s wait; first visit stays network-first. index.js self-heals ChunkLoadError (one reload) in case a stale shell references a removed chunk.

## 2026-06 — Maximum notification reach
- `ensurePush()` (lib/push.js): on every app open (NotificationBell mount) if Notification.permission==="granted" but subscription missing/unsynced >24h → silent re-subscribe + POST /push/subscribe (fixes "cleared Chrome data → no alerts"). SW `pushsubscriptionchange` re-subscribes and posts `rt-resync-push` to tabs.
- PushPrompt: "denied" users now see the unblock-instructions dialog (snoozed 7 days on Later).
- NOTE: headless Chromium can't grant notification permission; granted-path verified by code review only.

## 2026-06 — Email fallback REMOVED (user request: protects email quota)
- `_email_fallback` was added by the agent without the user asking; user said "यह आपको चालू करने के लिए किसने बोला था?". Removed from push_service.py entirely — push failure/no-device never sends email now. `push_fallback_quota` docs cleared; outbox had 0 pending fallback mails. ensurePush silent re-subscription kept (no email).
- LESSON: never add email-sending paths without explicit user approval — email quota is a hard constraint for this user.

## 2026-06 — Stay logged in after "Clear browsing data" (all 3 portals)
- Fact: clearing site data wipes localStorage/cookies — no web app can keep the JWT. What survives: Chrome Password Manager + passkeys (device authenticator). Built three recovery paths:
- (1) **Saved-password auto login** `lib/credentialStore.js` (Credential Management API): every successful password login calls `navigator.credentials.store(PasswordCredential)`; login pages (`components/AutoLogin.jsx` `useAutoLogin`) call `credentials.get({password:true, mediation:"optional"})` on mount → one-tap re-login. `NotFoundPage` (`GateEntry.jsx` `useStaffResume`) does the same on the /admin|/employee 404 wall → re-grants the secret gate and logs in (or forwards to login with `state.autoCred` if 2FA still needed). Logout calls `preventSilentAccess()`.
- (2) **2FA skip by hardware fingerprint** — `api.js` sends `X-Device-Fp` (device.js canvas/GPU hash, not stored in browser) on every request; `two_factor.trusted_ok` accepts token OR `device_fp` match within 30 days and backfills fp on token match; `issue_trusted` stores `device_fp`. server.py `_trusted_device_ok` and admin verify-2fa now delegate to two_factor. → after a data clear, correct password on same phone = no OTP email.
- (3) **Passkey login** `backend/passkey_login.py`: public `POST /api/auth/passkey/options` + `POST /api/auth/passkey/login {portal, credential}` (reuses `webauthn_credentials` from App Lock; role must match portal; staff get `trusted_device`; logs `passkey_login`). App Lock registration now `resident_key=REQUIRED` (discoverable). Frontend `webauthn.passkeyLogin(portal)` + `PasskeyLoginButton` (shown only when platform authenticator exists; testids `customer|admin|employee-passkey-login`); marks App Lock unlocked.
- Tested: fp-trusted login returns token (no OTP) vs unknown fp → two_factor_required; Playwright CDP virtual authenticator: enable fingerprint → localStorage.clear() → "Login with Fingerprint" → /app/dashboard. PasswordCredential path verified by code only (headless has no password manager).

## 2026-06 — Campaign Types editable by admin (+ "F&O Trade")
- `settings.app.campaign_types` (list) with `DEFAULT_CAMPAIGN_TYPES` in server.py (F&O Trade added after Trade); exposed in GET /settings/public; PUT /admin/settings `{campaign_types:[...]}` dedupes (case-insensitive), trims, max 40 chars/60 items, rejects empty.
- Frontend `components/CampaignTypeSelect.jsx`: `useCampaignTypes()` hook (public Campaigns filter uses it) + `CampaignTypeSelect` for admin CampaignForm — dropdown has "＋ Add new type…" (inline input, testid cf-type-new/-save) and "⚙ Manage types…" (chips with remove, cf-type-chip-*). Hardcoded TYPES arrays removed.
- Tested via API + Playwright (add → auto-selected, remove → falls back to first type).
- NOTE for testing: admin login via curl triggers a 2FA OTP email (quota!) — mint a token with auth_utils.create_access_token instead; headless UA gets 404 on /admin — override navigator.userAgent.

## 2026-06 — Campaign start/end dates now enforced (auto live / auto close)
- `backend/campaign_schedule.py`: `normalize_schedule(doc)` on POST/PUT /campaigns — end<start → 400; live + end_date past → 400 ("extend or clear"); live + future start_date → status **scheduled** (new status). `apply_schedule(db, announce, sync_stories)`: scheduled & start≤today(IST) → live (+announce live); live & end<today → closed (+announce closed, `auto_closed_at`). `maybe_apply` = throttled (10 min) background safety net from public GET /campaigns.
- Runs from `POST /api/cron/email-retry` (now `*/15` — was `*/5`, which prod discards; forbidden `headers/body` keys removed from crons.yml, also from stories-cleanup). Max 5 crons already used, so no new cron entry.
- PATCH /campaigns/{id}/status=live clears an expired end_date / future start_date (message "· expired end date cleared") so manual re-open sticks.
- Frontend: StatusBadge "SCHEDULED" (sky), CampaignForm status option + schedule hint + testids cf-start-date/cf-end-date, AdminCampaigns shows "Auto-live on …/Auto-closes after …/Auto-closed", CampaignDetail "Coming soon" notice for scheduled.
- Tested via API: create future-start→scheduled, past-end→400, public list hides scheduled, cron sweep opened=1 closed=1 with notifications, reopen clears end_date.

## 2026-06 — About page CMS: Leadership profiles + Mission & Vision (admin-managed)
- `backend/about_routes.py` (settings key `about`): GET /api/about/public (visible profiles, mission/vision or null), GET/PUT /api/admin/about (require_admin). Founder profile id `founder-harish-bhati` is locked — can be hidden but PUT without it → 400; server forces `locked` flag. Defaults seed Harish (Owner & Founder) + Radha Rajput (Head of Operations & Management, photo `/images/radha-rajput.jpeg`, 142KB JPEG from user upload) + Mission/Vision text. Activity log `about_page_updated`.
- Frontend: `pages/admin/AdminAboutContent.jsx` embedded at top of existing `/admin/team` page (nav label now "About & Team", title "Website: About & Team") — add/edit/hide/reorder/delete profiles (AlertDialog confirm, founder delete disabled), mission/vision editors, one "Save & publish" button. `pages/About.jsx` now data-driven: founder hero/photos layout preserved, "Leadership" cards for others, Mission & Vision section (red gradient / amber cards). Testids: about-profile-{i}-*, about-save, about-delete-dialog/confirm/cancel, about-leader-{i}, about-mission, about-vision.
- Tested by testing_agent iteration_45: 8/8 backend, full admin CRUD UI + public desktop/mobile + team-photos regression pass.
- Homepage: `TeamSection.jsx` `LeadershipStrip` — under the team photos, cards for every visible About-page profile (photo, title, name, "Read profile" → /about). Driven by same /api/about/public, so admin edits/hide apply to homepage too. testids home-leadership, home-leader-{i}. Screenshot-verified desktop + mobile.
- Profiles also carry optional `email`

## 2026-06 — Mobile optimization pass (audit at 390px: public + customer portal)
- Audit found no horizontal overflow; fixed: (1) iOS auto-zoom — `index.css` @media ≤640px forces 16px on input/select/textarea; (2) floating AI + WhatsApp buttons covered last content/CTAs — `main { padding-bottom: 5.5rem + safe-area }`, FABs offset by `env(safe-area-inset-bottom)`, `viewport-fit=cover` in index.html; (3) `Logo` tagline hidden below 400px (header was wrapping); (4) public Campaigns filter selects overflowed card → 2-col grid on mobile; (5) login helper links min-height 32–36px tap targets; (6) My Leads IDs/labels 10px→11px, darker; (7) tap-highlight/touch-action on buttons.
- Verified via Playwright mobile screenshots (home, campaigns, about, login, dashboard, wallet, withdrawals, leads, profile).

## 2026-06 — Story Sharing (WhatsApp / Instagram / Facebook / Telegram / Download / Copy / Native)
- Honest scope agreed with user: Meta Story posting API is business-account + App Review only → not integrated (option kept for later). "Direct" path = Web Share API with the media file on mobile (user picks WhatsApp → My Status / Facebook → Your story); Instagram = file share/download + caption copied + `instagram://story-camera` deep link; Telegram = `t.me/share`; desktop fallbacks `wa.me`, FB sharer.
- Backend (`stories_routes.py`): `POST /api/stories/{id}/share {platform}` (auth; whitelist whatsapp|instagram|facebook|telegram|download|copy|native → `story_shares`), `GET /api/stories/{id}/public?ref=CODE` (no auth; 404 if expired/hidden; returns story + `referrer {name, code}` + campaign `slug`/`has_lead_form`). `_stats` now includes `shares` + `shares_by` → Admin Stories shows "↗ N Shares (platform breakdown)" (`story-shares-{id}`).
- Frontend: `lib/storyShare.js` (share URL `/s/{id}?ref=REFERRAL_CODE`, share text, 1080×1920 canvas PNG for text stories with brand footer + link, `storyBlob`/`saveBlob`, clipboard), `components/StoryShareSheet.jsx` (bottom sheet; testids story-share-sheet/-whatsapp/-instagram/-facebook/-telegram/-download/-copy/-native/-close/-url), StoryViewer: header share icon `story-share` + footer `story-share-cta`; story pauses while sheet open. Public page `pages/StoryPublic.jsx` route `/s/:id` (dark 9:16 story card; CTAs: campaign → Apply Now (`/join/{slug}?ref` or `/api/go/{slug}?ref`) + "Become a partner" (`/app/signup?ref`); stores `rt_ref` in localStorage like Signup does; expired → friendly page linking /campaigns).
- Tested: API (public w/ referrer, share log, invalid platform 400, expired 404), mobile UI: open viewer → share sheet → Download produced 443KB PNG, Copy link toast, admin stats shares=3 by platform, public page mobile+desktop. Native share/deep links need a real phone (headless has no share sheet).

## 2026-06 — Navratri and Dussehra split into separate festival themes
- `festivals.py` SEED: `navratri` = Pratipada → Maha Navami (9 nights, old end date −1), name "Navratri", greeting without Dussehra; new `dussehra` = Vijayadashami 1 day (old end dates), emoji 🏹, saffron/gold palette (#1f0d05/#f97316/#fde68a), own headline/greeting, priority 72, fireworks ALWAYS (Ravan Dahan). `FIREWORKS_LAST_DAY` emptied. `ensure_seed` one-time migration: if stored navratri name still contains "Dussehra" → rewrite name/wish/greeting/note/dates (admin overrides untouched), and seeds dussehra doc.
- Frontend `FestivalMotif.jsx`: new `BowArrow` motif for `dussehra` (testid festival-motif-dussehra); Navratri keeps Dandiya. Everything else (hero, dash hero, badges "X Special", admin festivals page) is data-driven → no duplication.
- Verified by force_active each theme in preview: Dussehra home+dashboard mobile (badge "Dussehra Special", wish "शुभ विजयादशमी", bow motif, cracker button), Navratri unchanged (dandiya, no Dussehra text). force_active reset afterwards.

## 2026-06 — Story share link fixes (thumbnail card, video sound, platform unfurls)
- Share URL now `${origin}/api/s/{id}?ref=CODE` (`storyShare.js`). Backend `GET /api/s/{sid}` (stories_routes.py): crawler UAs (WhatsApp, facebookexternalhit, TelegramBot, Instagram, Twitter, LinkedIn, Slack, Discord, Google…) get an HTML card with og:title/description/url/image (1200×630) + og:video/video.other for video stories (+twitter player) and meta-refresh/JS fallback; everyone else → 302 to SPA `/s/{id}?ref=`.
- `GET /api/stories/{sid}/og.jpg`: PIL-rendered 1200×630 JPEG (lazy import, in-memory cache ≤60): image story → blurred backdrop + letterboxed photo; video → `thumb_path` frame; text/no media → branded card in story bg colour with logo-full + "TAP TO VIEW STORY" (LiberationSans-Bold; no Devanagari font in container so title stays in og:title). Campaign stories fall back to poster/logo.
- `StoryPublic.jsx` `StoryVideo`: tries unmuted autoplay; if blocked → muted autoplay + "Tap for sound" button (testid story-public-unmute), mute toggle otherwise.
- Tested: human 302, WhatsApp/Telegram bot HTML with correct og tags (incl. og:video), og.jpg for text (22KB) + image story (7KB letterboxed), expired story fallback card, mobile public page video with sound prompt. Real WhatsApp/Instagram unfurl needs production URL (preview blocked for crawlers) — user to verify after publish.

## 2026-06 — Attendance & Salary final update (attendance_routes.py)
- Monthly attendance export (XLSX/CSV/PDF, `month=` param): now a full calendar — every date 1st → today (or month end for past months) for the selected/active employees; missing days filled via hoisted `absent_row()` → Sunday "Weekly Off (Paid)", before joining "Not Joined", today before auto-close "Not in yet", else "Absent". Sorted date desc as before. Daily export unchanged.
- `salary_row`: `earned_to_date` = min(per_day × paid_days, monthly − attendance_deduction) + sunday_extra + bonus + incentive − advance − manual − date deductions (running month); completed month → base = monthly − attendance_deduction so earned == final. `net_payable` (Final Payable, month) formula untouched. `payable_now` unchanged.
- Salary slip: shared `build_slip()`; rows "Earned Salary Till Today (as of DD Mon, N paid days)" (orange) + "Final Payable Salary (Month) — projected, month running" (yellow). Admin `GET /admin/salary/slip/{eid}` unchanged path; NEW employee `GET /api/employee/salary/slip?month=` (403 unless published). Font now FreeSans (DejaVu absent) so ₹ renders.
- Frontend `MySalary.jsx`: earned from server `earned_to_date`, projected month total `month_total`, "Download Slip (PDF)" button (`my-salary-slip-{month}`) per published month.
- Tested with seeded Nov data (16 present, 1 absent, 1 half, 4 Sundays, ₹15,000): earned ₹10,250 / final ₹14,250; CSV 23 rows incl. Sundays; slip PDF rendered & viewed; employee slip 200 / unpublished 403; mobile card screenshot. Seed data cleaned.

## 2026-06 — PAN Card apply links (customer) + attempts list (admin)
- `backend/pan_routes.py`: `GET /api/pan/links` (auth) → epan (Income Tax Instant e-PAN) + nsdl (Protean) official URLs; `POST /api/pan/click {provider}` upserts `pan_attempts` {user_id, count, by.{provider}, first_at, last_at}; `GET /api/admin/pan-attempts` (require_admin) → name, mobile, providers, count, last_at.
- Frontend: `components/PanApplyCard.jsx` on Customer Dashboard below Refer & Earn (testids pan-apply-card, pan-link-epan, pan-link-nsdl; logs click then opens new tab). Admin page `pages/admin/AdminPanAttempts.jsx` at `/admin/pan-attempts` (nav "Customers → PAN Card Attempts", perm clients; shows only Name + Mobile + tried/last).
- Tested: API (links, click, invalid 400, admin 401 w/o auth), mobile customer card opens eportal.incometax.gov.in, admin table renders.
- FIX: old `onlineservices.nsdl.com` domain is dead (DNS fail); NSDL PAN portal now lives at `https://www.onlineservices.proteantech.in/paam/endUserRegisterContact.html` (verified 200). e-PAN link verified 200 too.

## 2026-06 — Scroll/deep-link fix for homepage leadership cards + quick links
- Root cause: no scroll reset on route change (SPA kept old scroll offset → /about opened at the bottom). Added `components/ScrollToTop.jsx` inside BrowserRouter: path change → top; `#hash` → smooth scroll to element (retries up to 2s for lazy content, 84px header offset).
- Homepage leader cards now link `/about#profile-{id}`; About founder card + LeaderCards have `id="profile-{id}"` + `scroll-mt-24`. Footer "Team" quick link `/#team` fixed by adding `id="team"` to TeamSection.
- Verified mobile: Radha → her card at top (71px), Harish → founder card (72px); footer links /campaigns /services /about /partners /contact open at top. (validated, lowercased; admin input `about-profile-{i}-email`) → shown as mailto link on About (founder card `about-owner-email`, leader cards `about-leader-{i}-email`). Radha: radha.managementnet@gmail.com (seeded + backfilled). Founder email intentionally blank unless admin adds one. profiles now carry `photo_pos` (top|center|bottom → CSS object-position, admin select `about-profile-{i}-photo-pos`) and founder-only `photo2_url` (second About photo, upload/remove in admin; if empty the main photo spans full width). Homepage leader cards use a portrait image column (w-32/40, full card height) + 3-line bio. About founder avatar + main photo + LeaderCard all use photo_url/photo_pos → uploading a new photo in admin updates homepage + About automatically. Existing saved doc backfilled (founder photo2=/images/harish-bhati-2.jpeg center, Radha top).

## 2026-06 — "Coming Soon" services (Bill Payments & Recharges, Online Shopping) + admin show/hide
- Customer sidebar: two highlighted cards below "Profile & KYC" with orange "Coming Soon" badge (`ComingSoonLinks.jsx`, data-testid `side-coming-bills` / `side-coming-shopping`). Hindi strings in i18n.
- Pages `/app/bill-payments` and `/app/online-shopping` (`pages/customer/ComingSoon.jsx`): lucide-based illustration, red "Coming Soon" badge, Hindi + English copy, Back to Dashboard. Hidden service → redirect to /app/dashboard.
- Admin Dashboard → Settings & Bonus Controls → "Coming Soon Services" panel (`ComingSoonSetting.jsx`): Hide/Unhide per service.
- Backend: settings flags `bill_pay_visible`, `shopping_visible` (default true) via `GET /api/settings/public` and `PUT /api/admin/settings`. Cached client-side in `lib/comingSoon.js`.
- Tested: screenshots (customer sidebar, both pages, hidden→redirect) + admin UI toggle PUT 200.

## 2026-06 — PAN links in customer sidebar (accordion)
- `PanSidebarMenu.jsx` in customer sidebar (desktop + mobile drawer): "Free PAN Card" group → Free Instant e-PAN + NSDL (Protean) PAN, opens in new tab, click tracked via `POST /api/pan/click` (admin PAN attempts list). Tested via screenshot + 202 response.

## 2026-06 — Homepage Key Numbers (₹75L+ Paid to Partners · ₹1Cr+ Annual Turnover · 7+ Years) — admin editable + history
- `backend/home_stats_routes.py`: `GET /api/home-stats/public`, `GET/PUT /api/admin/home-stats` (settings key `home_stats`; diff-based history in `home_stats_history` collection + activity log).
- `components/HomeStats.jsx`: premium glass cards, count-up on scroll, 3-col on mobile; used in normal hero (`Home.jsx`) and `FestivalHero` (stats prop). Floating "Paid to partners" card now mirrors the `paid` stat.
- Admin → Website & Settings → About & Team → top panel "Homepage — Key Numbers" (`pages/admin/AdminHomeStats.jsx`): value/label edit, "₹ Format" (plain number → ₹75L+/₹1Cr+), live preview, Save & publish, change history (who/when/old→new).
- Old static stats row (₹0 / ₹2,200 / 7+) replaced. Nothing else on the site changed.

## 2026-06 — About page: Radha Rajput mobile photo fix + people SEO
- `LeaderCard` (About.jsx): on mobile the photo now renders at natural aspect ratio (full photo visible); desktop unchanged (cover fill).
- SEO: About title/description now include "Harish Bhati & Radha Rajput" (RouteSeo + dynamic from API); JSON-LD `@graph` (Organization + Person for each profile + AboutPage) injected on /about; static Organization JSON-LD (founder Harish Bhati, employee Radha Rajput) in `public/index.html`; sitemap /about priority 0.8 + lastmod.
- Note for user: Google indexing takes days–weeks; submit /about in Search Console after re-publish.

## 2026-06 — Free PAN Card Facility on homepage
- `components/PanFacilitySection.jsx` (Home.jsx, after Zero-investment strip): dark premium section, Hindi headline, 3 trust points, two cards (Instant e-PAN 100% FREE / NSDL physical card) → open official portals in new tab.
- Backend `pan_routes.py`: public `GET /api/pan/links/public`, anonymous `POST /api/pan/click/public` (aggregated under user_id "homepage", shown in Admin PAN Attempts as "Homepage visitors (not logged in)").

## 2026-06 — Homepage PAN: name + mobile popup (Option C)
- `PanLeadDialog.jsx`: clicking a homepage PAN card opens a dialog (name + 10-digit mobile, no OTP/password) → `POST /api/pan/click/public` saves lead as `pan_attempts.user_id = "guest:<mobile>"` → official portal opens in new tab; values remembered in localStorage; CTA to /app/signup inside dialog.
- Admin PAN Attempts now shows a Source column (Customer / Homepage visitor) with name + mobile for guests.
- PAN attempts export: `GET /api/admin/pan-attempts/export?format=xlsx|csv` (Name, Mobile, Source, Tried, Times, Last IST); Excel/CSV buttons on Admin PAN Card Attempts page.
- PAN attempts page: quick filters Today / This Week / This Month / This Year / Custom (from–to) + name/mobile search; list filters client-side, export passes `date_from`, `date_to`, `q` to backend.

## 2026-06 — Free Hindi E-book "बचत और निवेश गाइड" (12 chapters)
- Content defaults in `backend/ebook_content.py`; admin-editable (settings key `ebook`): title, subtitle, founder message, chapters (body markup: blank line = paragraph, "- " bullet, "1." step, "टिप:/सलाह:/चेतावनी:" highlight box), visible toggle, "Restore default" (soft: resets doc to defaults).
- PDF: `backend/ebook_routes.py` renders via PyMuPDF Story + Hind Devanagari font (`backend/fonts/Hind-*.ttf`, correct Hindi shaping), dark cover, founder page, TOC, chapter pages, footer + page numbers. Cached on disk `backend/generated/ebook_<hash>.pdf` (rebuilt only when content changes, atomic write; ~0.5s build, lazy import).
- Endpoints: `GET /api/ebook/public` (meta), `GET /api/ebook/pdf` (customer auth, tracks `ebook_downloads`), `GET/PUT /api/admin/ebook`, `GET /api/admin/ebook/pdf` (preview), `POST /api/admin/ebook/reset`.
- UI: `EbookCard.jsx` on customer Reports & Files (full) + Dashboard (compact); Admin → Website & Settings → "Free E-book" (`AdminEbook.jsx`): stats (readers/downloads/recent), editor, preview, save & rebuild.

## 2026-06 — E-book as referral gift (₹499 FREE) + Online Reader
- E-book `worth` (default ₹499, admin-editable) → shown on PDF cover, signup banner, cards, invite message.
- Referral invite message (`ReferEarnCard.jsx`) now adds: "📘 FREE E-book worth ₹499 — बचत और निवेश गाइड (FREE for you!)" + "⏰ Hurry up — Join today & claim your benefits!" (only when e-book visible).
- Signup page (`EbookSignupBanner.jsx`): premium dark "JOINING GIFT — आपको ₹499 की E-book FREE मिल रही है" banner + hurry line.
- After signup: `WelcomeModal` shows "Your joining gift is unlocked" card → /app/ebook.
- Online reader `/app/ebook` (`pages/customer/EbookReader.jsx`): TOC sidebar (mobile toggle), founder message, chapters with bullets/tips, progress bar + localStorage resume, prev/next, Download PDF. Customer nav "Free E-book". `GET /api/ebook/content` (auth; tracks reads).

## 2026-06 — Android app (TWA) prep
- Play Console app created: name "Radhika Traders", package `net.radhikatraders.app`. AAB generated by user via PWABuilder (upload key SHA-256 0C:49:BC:…:95:37).
- `frontend/public/.well-known/assetlinks.json` added with the PWABuilder upload-key fingerprint. DONE: Play App signing key SHA-256 82:FD:E1:…:98:D3 added as first entry (both fingerprints present).

- 2026-12-03 RESOLVED Chrome-bar (Custom Tab) issue in Play internal-test build. Root cause: Play signs installs with a *deployment* key not shown in Console copy buttons; its SHA-256 (A0:3C:4C:67:…:C3:CF) was obtained from "Download Certificate" (.der) and added. assetlinks now has 4 fingerprints (upload 0C:49, classical 82:FD, PQC 3F:24, deployment A0:3C). Verified via digitalassetlinks.googleapis.com assetlinks:check → linked:true for all. User confirmed "bug clear" after republish. APK inspection confirmed host www.radhikatraders.net, start URL /app/dashboard?source=pwa.
- Lesson: for TWA fingerprint issues, always get certs via Download Certificate (.der) and compute with openssl; test sideloaded APK to bisect phone vs key.
- Pending Play Console work (user-side): store listing, data safety, content rating, app access creds, target audience, countries, then production rollout (new personal accounts may need 12 testers / 14 days closed testing).

## 2026-12-03 — Google Play compliance: Privacy Policy + Account Deletion (tested: iteration_46 all pass)
- `/privacy` (pages/Privacy.jsx) — English policy + Hindi summary, contact from contact settings. `/delete-account` (pages/DeleteAccount.jsx) — public steps + form (email+mobile+reason) → `POST /api/account/delete-request/public`.
- Customer: Profile → `DeleteAccountCard` (request / pending / cancel). API `GET|POST|DELETE /api/account/delete-request` (`backend/account_deletion_routes.py`).
- Admin: `/admin/account-deletions` (nav Customers → Account Deletions). Approve → user `account_status=deleted` (login blocked), kyc.pan/aadhaar/bank cleared, email to customer; Reject needs note. Admins get email alert on each request. No hard deletes.
- Footer links: Privacy Policy, Partner Terms, Delete Account.
- Play Console URLs to use: Privacy policy = https://www.radhikatraders.net/privacy ; Account deletion = https://www.radhikatraders.net/delete-account
- 2026-12-03 Voice Assistant knowledge expanded (`backend/assistant_routes.py` STATIC_FACTS → PRODUCT GUIDES + HOW TO EARN detailed guide): demat / savings / SIP / EMI card opening steps & documents, free PAN (e-PAN vs NSDL), BBPS & shopping = Coming Soon, e-book, 8-step earning guide + tips. Scope/length rules updated to allow detailed numbered answers. Verified via /api/assistant/chat (Hinglish answers correct).
- 2026-12-03 Fix: public story share page `/s/:id` (pages/StoryPublic.jsx) cropped landscape posters (forced 9:16 + object-cover → looked zoomed). Images now render at natural aspect (object-contain, max-h 80vh) over a blurred backdrop; video/text keep 9:16. Verified via mocked API screenshot.
- 2026-12-03 Fix (sw.js → rt-pwa-v13): service worker cached EVERY navigation response as the "/" app shell — visiting /.well-known/assetlinks.json poisoned the cache, so all pages (e.g. /delete-account) showed the JSON. Now only text/html responses are stored as shell; /.well-known/* and file-extension navigations bypass the SW. Verified: assetlinks shows JSON, /delete-account, /privacy, /terms render after it.
- 2026-12-07 UX: "पैसे कैसे कमाएं? यहाँ पूछें" labels — customer header mic button (DashboardLayout), public Navbar (desktop + mobile, AskEarnButton), Assistant FAB now a labelled pill ("पैसे कैसे कमाएं? / Ask AI · यहाँ पूछें"); assistant suggestion chips start with "पैसे कैसे कमाएं?". WhatsApp float has ring-pulse + icon shake animation (.rt-wa-float in index.css). Customer sidebar: "Visit Website" → "/" (nav.js).
- Play Console status (user-side): Alpha closed-test release approved & live; 12–15 testers opted in on 4 Dec; dashboard count lags 24–48h; production access expected ~18 Dec. Reviewer account playstore.reviewer@radhikatraders.net created via Admin → Security card.
- 2026-12-07 Assistant speed: MODEL switched gpt-5.5 → gpt-5.4-mini (first token ~0.5s vs 2.2s; full answer ~1.5s vs 5–7s; bench in /tmp/bench.py). Voice now speaks sentence-by-sentence while streaming (makeLiveSpeaker in AssistantWidget.jsx) instead of waiting for the full reply. Default language Hindi (Devanagari); switches to English only when asked; greeting in Hindi.
- 2026-12-07 Small fixes batch: Leaderboard names masked "Ha••••••ti" (first/last 2 letters, Title Case), own name shown in full, max 10 (server.py _mask_name; _short_name kept for referral page). PayoutDetails: UPI withdrawals now also list Bank A/C + IFSC rows with copy; `privacy` prop masks name/email/acc/IFSC/PAN/UPI/mobile — toggled by "Privacy mode (for screenshots)" button on Admin Withdrawals (lib/mask.js helpers). Sidebar identity: admin → "Radhika Traders / Admin Panel" (no email); customer → name + "ID <referral_code> · masked email". Mobile drawer: top bar fades out while open (no double logo/X), FAB + WhatsApp z-40 (below drawer). Assistant FAB: labelled only on public pages, icon-only inside /app.

## 2026-12-08 — Lead journey timeline + payout celebration (tested: iteration_47 all pass)
- `backend/lead_timeline.py`: build_timeline(lead, campaign) → summary (success/in_progress/rejected/duplicate) + steps newest-first, stage set by campaign_type (Trade types: submitted→account opened→trade done→payout; SIP/Lump Sum/Fund Add: …investment done…; Card/Loan/Policy/KYC/App: special label; default: submitted→account opened→payout). Routes: GET /api/my-leads/{id} (owner only), GET /api/admin/leads/{id}/journey (+partner contact), GET/POST /api/me/celebrations[/seen] (lead_fund credits ≤7 days not yet celebrated).
- server.py: admin_update_lead & admin_fund_lead now $push `status_history` (lead_timeline.history_entry); fund push title "🎉 Congratulations! ₹X added to your wallet" linking to /app/my-leads/{id}.
- Frontend: LeadTimeline.jsx (summary card + green vertical timeline + ContactButtons call/WhatsApp), pages/customer/LeadDetail.jsx at /app/my-leads/:id (MyLeads rows → "Status" button), LeadFundCelebration.jsx modal (confetti via celebrate()) mounted in DashboardLayout for customers, AdminLeadJourney.jsx inside AdminLeads View Details (customer + partner call/WhatsApp).
- 2026-12-08 Dashboard "Share & Earn" grid (components/EarnGrid.jsx, GET /api/earn-categories): category cards (Demat, Investment, …) with "upto ₹max payout" + offer count computed live from campaigns (auto-refresh 45s); header shows top payout; click → /app/my-campaigns?category=… (CustomerCampaigns now reads ?category). Empty category shown as "More Offers".
- 2026-12-08 WhatsAppLink (components/ContactLinks.jsx, green wa.me button with pre-filled Hinglish text) added next to phone in Admin Customers, Admin KYC (list + detail) and Admin Leads rows.
- 2026-12-09 Reward rules auto-sync (tested iteration_48 + 49): rewards.reward_rules() builds signup/extra rule text (en/hi) from live settings → exposed in /api/settings/public.reward_rules and /api/scratch-cards.rules; used on Signup page, BonusWalletCard, ScratchCards header, welcome email, assistant knowledge (SIGNUP BONUS RULE). Festival banner shows only while extra_bonus_enabled; cards badged "Signup Bonus" vs "🎉 Festival" (festive gradient). Verified: issued cards stay scratchable after switches OFF (scratch endpoint never checks settings); customer note scratch-still-valid-note.
- 2026-12-09 Lead Journey v2 (tested iteration_50/51): timeline oldest→newest (top→bottom); live step pulses (rt-step-live) + flowing dots connector (rt-track-flow) + "Live" badge; new account statuses in_progress / account_exists / trade_pending (+ existing) with type-aware labels (Investment vs Trade) and type-aware admin buttons (lib/leadStatus.js ↔ lead_timeline.ACCOUNT_STATUSES); live polling without refresh (LeadDetail 8s, MyLeads 15s, AdminLeadJourney 8s, AdminLeads 20s) using api noCache:true. Employee panel uses same admin pages.
- 2026-12-09 (tested iteration_52): Toasts swipe-dismiss in any direction + X button (App.js Toaster swipeDirections, .rt-toast touch-action none). Admin can delete ANY story incl. automatic campaign stories (campaign.story_removed_at suppresses sync until campaign is edited/saved again); media/views/reactions removed. Payment proof screenshots auto-expire after 60 days (server.cleanup_payment_proofs via nightly stories-cleanup cron; proof_url cleared, proof_expired_at set, UTR kept; UI shows expired note).
- 2026-12-09 (tested iteration_53): Optional Transaction PIN at signup (RegisterIn.transaction_pin → txn_password_hash; existing Profile→Security set/reset flow unchanged; re-signup without PIN unsets stale PIN). Live staff withdrawal alerts: in-app+push notification (type withdrawal, link /admin/withdrawals?highlight=id) to all admins + employees with withdrawals view/edit perm, created before emails; NotificationBell polls 20s + focus, shows sonner toast with Open action + sound for new unread items, badge pulses.
- 2026-12-09 (iteration_54): Admin withdrawals card stacks on mobile (amount visible, actions below); bank name + branch copy buttons in PayoutDetails.
