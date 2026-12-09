import "@/App.css";
import { lazy, Suspense, useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import api from "./lib/api";
import { prefetchForRole } from "./lib/prefetch";
import { PwaEntry, isStandalone } from "./components/PwaEntry";
import { GateOrNotFound, NotFoundPage } from "./components/GateEntry";
import { RouteSeo } from "./components/RouteSeo";
import { hasGate, isBot } from "./lib/gate";
import { getToken, portalFromPath } from "./lib/portal";
import { NetworkBanner } from "./components/NetworkBanner";
import { Toaster } from "sonner";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ScrollToTop } from "./components/ScrollToTop";
import { WhatsAppFloat } from "./components/WhatsAppFloat";
import { AssistantWidget } from "./components/AssistantWidget";
import { VisitTracker } from "./components/VisitTracker";
import { InstallPrompt } from "./components/InstallPrompt";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { ShutdownGate } from "./components/ShutdownGate";
import { CelebrationLayer } from "./components/Celebration";
import MaintenancePage from "./pages/MaintenancePage";

import Home from "./pages/Home";
import LeadForm from "./pages/LeadForm";
import { prefetchJoinFromLocation } from "./lib/joinPrefetch";

const loadLogin = () => import("./pages/auth/Login");
const loadDashboard = () => import("./pages/customer/CustomerDashboard");
const Login = lazy(loadLogin);
const OfferEnded = lazy(() => import("./pages/OfferEnded"));
const CustomerDashboard = lazy(loadDashboard);

// Kick off the most likely next chunk immediately, in parallel with the auth check.
try {
  const p = window.location.pathname;
  if (p.startsWith("/app/dashboard") || (getToken() && p === "/")) loadDashboard();
  else if (p.startsWith("/join/")) prefetchJoinFromLocation();
  else if (p === "/app/login") loadLogin();
} catch {}

const About = lazy(() => import("./pages/About"));
const Services = lazy(() => import("./pages/Services"));
const Contact = lazy(() => import("./pages/Contact"));
const Campaigns = lazy(() => import("./pages/Campaigns"));
const StoryPublic = lazy(() => import("./pages/StoryPublic"));
const CampaignDetail = lazy(() => import("./pages/CampaignDetail"));
const Partners = lazy(() => import("./pages/Partners"));
const Signup = lazy(() => import("./pages/auth/Signup"));
const Terms = lazy(() => import("./pages/Terms"));
const Privacy = lazy(() => import("./pages/Privacy"));
const DeleteAccount = lazy(() => import("./pages/DeleteAccount"));
const AdminAccountDeletions = lazy(() => import("./pages/admin/AdminAccountDeletions"));
const AdminLogin = lazy(() => import("./pages/auth/AdminLogin"));
const ForgotPassword = lazy(() => import("./pages/auth/ForgotPassword"));
const ForgotEmail = lazy(() => import("./pages/auth/ForgotEmail"));

const Wallet = lazy(() => import("./pages/customer/Wallet"));
const Withdrawals = lazy(() => import("./pages/customer/Withdrawals"));
const Profile = lazy(() => import("./pages/customer/Profile"));
const WelcomeLetter = lazy(() => import("./pages/customer/WelcomeLetter"));
const Statements = lazy(() => import("./pages/customer/Statements"));
const CustomerCampaigns = lazy(() => import("./pages/customer/CustomerCampaigns"));
const MyLeads = lazy(() => import("./pages/customer/MyLeads"));
const LeadDetail = lazy(() => import("./pages/customer/LeadDetail"));
const Reports = lazy(() => import("./pages/customer/Reports"));
const ComingSoon = lazy(() => import("./pages/customer/ComingSoon"));
const EbookReader = lazy(() => import("./pages/customer/EbookReader"));

const AdminDashboard = lazy(() => import("./pages/admin/AdminDashboard"));
const AdminCampaigns = lazy(() => import("./pages/admin/AdminCampaigns"));
const AdminCategories = lazy(() => import("./pages/admin/AdminCategories"));
const AdminCustomers = lazy(() => import("./pages/admin/AdminCustomers"));
const AdminWithdrawals = lazy(() => import("./pages/admin/AdminWithdrawals"));
const AdminBanners = lazy(() => import("./pages/admin/AdminBanners"));
const AdminStories = lazy(() => import("./pages/admin/AdminStories"));
const AdminFestivals = lazy(() => import("./pages/admin/AdminFestivals"));
const AdminKyc = lazy(() => import("./pages/admin/AdminKyc"));
const AdminPanAttempts = lazy(() => import("./pages/admin/AdminPanAttempts"));
const AdminBroadcast = lazy(() => import("./pages/admin/AdminBroadcast"));
const AdminEmailLog = lazy(() => import("./pages/admin/AdminEmailLog"));
const AdminLeads = lazy(() => import("./pages/admin/AdminLeads"));
const AdminSecurity = lazy(() => import("./pages/admin/AdminSecurity"));
const AdminReports = lazy(() => import("./pages/admin/AdminReports"));
const AdminDedicatedReferrals = lazy(() => import("./pages/admin/AdminDedicatedReferrals"));
const AdminEmployees = lazy(() => import("./pages/admin/AdminEmployees"));
const AdminActivityLogs = lazy(() => import("./pages/admin/AdminActivityLogs"));
const AdminWallets = lazy(() => import("./pages/admin/AdminWallets"));
const AdminContact = lazy(() => import("./pages/admin/AdminContact"));
const AdminTeam = lazy(() => import("./pages/admin/AdminTeam"));
const AdminEbook = lazy(() => import("./pages/admin/AdminEbook"));
const AdminAttendance = lazy(() => import("./pages/admin/AdminAttendance"));
const AdminEmployeeKyc = lazy(() => import("./pages/admin/AdminEmployeeKyc"));
const AdminSuspicious = lazy(() => import("./pages/admin/AdminSuspicious"));
const EmployeeKyc = lazy(() => import("./pages/employee/EmployeeKyc"));
const EmployeeAttendance = lazy(() => import("./pages/employee/EmployeeAttendance"));
const EmployeeLogin = lazy(() => import("./pages/auth/EmployeeLogin"));
const EmployeeDashboard = lazy(() => import("./pages/employee/EmployeeDashboard"));

// Keeps the branded splash up until the first route chunk has rendered, then hands over with a fade.
const Fallback = () => {
  useEffect(() => { window.__rtHoldSplash = true; return () => { window.__rtHoldSplash = false; window.__rtSplashDone?.(); }; }, []);
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F8FAFC] dark:bg-[#0B0F17]" data-testid="route-loading">
      <div className="fixed inset-x-0 top-0 h-0.5 overflow-hidden bg-slate-200/60"><div className="rt-topbar h-full w-2/5 rounded-full bg-gradient-to-r from-red-600 to-amber-500" /></div>
      <img src="/images/logo-tile.png" alt="" className="h-14 w-14 animate-pulse rounded-2xl object-cover shadow-lg ring-1 ring-amber-500/40" />
    </div>
  );
};

function SplashDismiss() {
  useEffect(() => { const t = setTimeout(() => { if (!window.__rtHoldSplash) window.__rtSplashDone?.(); }, 80); return () => clearTimeout(t); }, []);
  return null;
}

// Keeps the auth session in step with the portal the URL belongs to (/, /employee, /admin).
// Also hides staff panels behind their secret entry link: without it, /admin/* and /employee/* look like a missing page.
function PortalSync({ children }) {
  const { switchPortal } = useAuth();
  const { pathname } = useLocation();
  const portal = portalFromPath(pathname);
  useEffect(() => {
    switchPortal(portal);
    const m = document.getElementById("rt-manifest");
    if (m) m.href = portal === "admin" ? "/manifest-admin.json" : portal === "employee" ? "/manifest-employee.json" : "/manifest.json";
  }, [pathname]); // eslint-disable-line react-hooks/exhaustive-deps
  if (portal !== "customer" && (isBot() || (!hasGate(portal) && !(portal === "admin" && hasGate("employee")) && !isStandalone()))) return <NotFoundPage />;
  return children;
}

// Warm all route chunks while the browser is idle so the first click on any menu item is instant.
const CUSTOMER_CHUNKS = [() => import("./pages/customer/Wallet"), () => import("./pages/customer/Withdrawals"), () => import("./pages/customer/Profile"), () => import("./pages/customer/CustomerCampaigns"), () => import("./pages/customer/MyLeads"), () => import("./pages/customer/Statements"), () => import("./pages/customer/Reports"), () => import("./pages/customer/WelcomeLetter"), () => import("./pages/CampaignDetail")];
const ADMIN_CHUNKS = [() => import("./pages/admin/AdminDashboard"), () => import("./pages/admin/AdminCampaigns"), () => import("./pages/admin/AdminCustomers"), () => import("./pages/admin/AdminLeads"), () => import("./pages/admin/AdminKyc"), () => import("./pages/admin/AdminWithdrawals"), () => import("./pages/admin/AdminBanners"), () => import("./pages/admin/AdminBroadcast"), () => import("./pages/admin/AdminReports"), () => import("./pages/admin/AdminSecurity"), () => import("./pages/admin/AdminCategories"), () => import("./pages/admin/AdminDedicatedReferrals"),
  () => import("./pages/admin/AdminEmployees"), () => import("./pages/admin/AdminAttendance"), () => import("./pages/admin/AdminActivityLogs"), () => import("./pages/admin/AdminWallets"), () => import("./pages/admin/AdminContact"), () => import("./pages/admin/AdminTeam"), () => import("./pages/admin/AdminEmployeeKyc"), () => import("./pages/employee/EmployeeKyc")];
function ChunkPrefetcher() {
  const { user } = useAuth();
  useEffect(() => {
    if (!user) return;
    const list = user.role === "admin" || user.role === "employee" ? ADMIN_CHUNKS : CUSTOMER_CHUNKS;
    const run = () => list.forEach((l) => l().catch(() => {}));
    const idle = window.requestIdleCallback || ((cb) => setTimeout(cb, 1200));
    const id = idle(run);
    const dataId = setTimeout(() => prefetchForRole(user.role), 3500);
    return () => { (window.cancelIdleCallback || clearTimeout)(id); clearTimeout(dataId); };
  }, [user?.id, user?.role]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

const C = (el) => <ProtectedRoute role="customer">{el}</ProtectedRoute>;
const A = (el, perm) => <ProtectedRoute role="admin" perm={perm}>{el}</ProtectedRoute>;
const E = (el) => <ProtectedRoute role="employee">{el}</ProtectedRoute>;

// Customer app now lives under /app/* (its own PWA scope). Old links keep working.
const LEGACY_CUSTOMER_PATHS = ["/login", "/signup", "/forgot-password", "/forgot-email", "/dashboard", "/my-campaigns", "/wallet", "/withdrawals", "/statements", "/profile", "/welcome-letter", "/my-leads", "/reports"];
function LegacyRedirect({ to }) {
  const { search } = useLocation();
  return <Navigate to={`${to}${search}`} replace />;
}

function MaintenanceRoute() {
  const [state, setState] = useState(null);
  const check = () => api.get("/status/public").then(({ data }) => setState(data)).catch(() => {});
  useEffect(() => { check(); }, []);
  if (state && !state.active) return <Navigate to="/" replace />;
  return <MaintenancePage state={state || { message: "" }} onRecheck={check} />;
}

function App() {
  return (
    <AuthProvider>
      <Toaster position={window.matchMedia("(min-width: 768px)").matches ? "bottom-center" : "top-center"} richColors closeButton swipeDirections={["left", "right", "top", "bottom"]} toastOptions={{ classNames: { toast: "rt-toast" } }} />
      <BrowserRouter>
        <RouteSeo />
        <ScrollToTop />
        <ShutdownGate>
        <Suspense fallback={<Fallback />}>
          <SplashDismiss />
          <PwaEntry />
          <PortalSync>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/maintenance" element={<MaintenanceRoute />} />
            <Route path="/about" element={<About />} />
            <Route path="/services" element={<Services />} />
            <Route path="/contact" element={<Contact />} />
            <Route path="/campaigns" element={<Campaigns />} />
            <Route path="/campaign/:slug" element={<CampaignDetail />} />
            <Route path="/s/:id" element={<StoryPublic />} />
            <Route path="/partners" element={<Partners />} />
            <Route path="/offer-ended" element={<OfferEnded />} />
            <Route path="/join/:slug" element={<LeadForm />} />

            {LEGACY_CUSTOMER_PATHS.map((p) => <Route key={p} path={p} element={<LegacyRedirect to={`/app${p}`} />} />)}
            <Route path="/app/login" element={<Login />} />
            <Route path="/app/signup" element={<Signup />} />
            <Route path="/terms" element={<Terms />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/delete-account" element={<DeleteAccount />} />
            <Route path="/admin/login" element={<AdminLogin />} />
            <Route path="/employee/login" element={<EmployeeLogin />} />
            <Route path="/employee" element={E(<EmployeeDashboard />)} />
            <Route path="/app/forgot-password" element={<ForgotPassword />} />
            <Route path="/admin/forgot-password" element={<ForgotPassword portal="admin" />} />
            <Route path="/app/forgot-email" element={<ForgotEmail />} />

            <Route path="/app/dashboard" element={C(<CustomerDashboard />)} />
            <Route path="/app/my-campaigns" element={C(<CustomerCampaigns />)} />
            <Route path="/app/wallet" element={C(<Wallet />)} />
            <Route path="/app/withdrawals" element={C(<Withdrawals />)} />
            <Route path="/app/statements" element={C(<Statements />)} />
            <Route path="/app/profile" element={C(<Profile />)} />
            <Route path="/app/welcome-letter" element={C(<WelcomeLetter />)} />
            <Route path="/app/my-leads" element={C(<MyLeads />)} />
            <Route path="/app/my-leads/:id" element={C(<LeadDetail />)} />
            <Route path="/app/reports" element={C(<Reports />)} />
            <Route path="/app/bill-payments" element={C(<ComingSoon kind="bills" />)} />
            <Route path="/app/ebook" element={C(<EbookReader />)} />
            <Route path="/app/online-shopping" element={C(<ComingSoon kind="shopping" />)} />

            <Route path="/admin" element={A(<AdminDashboard />)} />
            <Route path="/admin/campaigns" element={A(<AdminCampaigns />, "campaigns")} />
            <Route path="/admin/categories" element={A(<AdminCategories />, "campaigns")} />
            <Route path="/admin/customers" element={A(<AdminCustomers />, "clients")} />
            <Route path="/admin/withdrawals" element={A(<AdminWithdrawals />, "withdrawals")} />
            <Route path="/admin/banners" element={A(<AdminBanners />, "campaigns")} />
            <Route path="/admin/stories" element={A(<AdminStories />, "campaigns")} />
            <Route path="/admin/festivals" element={A(<AdminFestivals />)} />
            <Route path="/admin/kyc" element={A(<AdminKyc />, "clients")} />
            <Route path="/admin/pan-attempts" element={A(<AdminPanAttempts />, "clients")} />
            <Route path="/admin/account-deletions" element={A(<AdminAccountDeletions />)} />
            <Route path="/admin/broadcast" element={A(<AdminBroadcast />, "reports")} />
            <Route path="/admin/email-log" element={A(<AdminEmailLog />)} />
            <Route path="/admin/leads" element={A(<AdminLeads />, "leads")} />
            <Route path="/admin/security" element={A(<AdminSecurity />)} />
            <Route path="/admin/reports" element={A(<AdminReports />, "reports")} />
            <Route path="/admin/dedicated-referrals" element={A(<AdminDedicatedReferrals />)} />
            <Route path="/admin/employees" element={A(<AdminEmployees />)} />
            <Route path="/admin/activity-logs" element={A(<AdminActivityLogs />)} />
            <Route path="/admin/wallets" element={A(<AdminWallets />, "payments")} />
            <Route path="/admin/contact" element={A(<AdminContact />)} />
            <Route path="/admin/team" element={A(<AdminTeam />)} />
            <Route path="/admin/ebook" element={A(<AdminEbook />)} />
            <Route path="/admin/attendance" element={A(<AdminAttendance />)} />
            <Route path="/admin/employee-kyc" element={A(<AdminEmployeeKyc />)} />
            <Route path="/admin/suspicious-signups" element={A(<AdminSuspicious />)} />
            <Route path="/employee/kyc" element={E(<EmployeeKyc />)} />
            <Route path="/employee/attendance" element={E(<EmployeeAttendance />)} />
            <Route path="*" element={<GateOrNotFound />} />
          </Routes>
          </PortalSync>
        </Suspense>
        </ShutdownGate>
        <WhatsAppFloat />
        <AssistantWidget />
        <VisitTracker />
        <InstallPrompt />
        <NetworkBanner />
        <CelebrationLayer />
        <ChunkPrefetcher />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
