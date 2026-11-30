import { useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import CRMLayout from "@/components/CRMLayout";
import { crmSession } from "@/lib/crm-session";

export default function CRMPrivateLayout() {
  const [signedIn, setSignedIn] = useState(!crmSession);
  const location = useLocation();
  const [isAdmin, setIsAdmin] = useState(false);
  const [dashboardAccess, setDashboardAccess] = useState({
    expenses: !crmSession,
    linkedin: !crmSession,
  });
  const [ready, setReady] = useState(!crmSession);
  const queryClient = useQueryClient();

  useEffect(() => {
    const listener = crmSession?.auth.onAuthStateChange((event, session) => {
      if (event === "SIGNED_OUT") queryClient.clear();
      setSignedIn(Boolean(session));
      const metadata = session?.user.app_metadata;
      const admin = metadata?.crm_role === "admin";
      const linkedinRole = metadata?.project_roles?.linkedin_sourcing;
      setIsAdmin(admin);
      setDashboardAccess({
        expenses: admin || (Array.isArray(metadata?.expense_roles) && metadata.expense_roles.some(
          (role: unknown) => typeof role === "string" &&
            /^(viewer|editor):(SHARED|Nucleo_tecnologico|Mailerblend)$/.test(role),
        )),
        linkedin: admin || linkedinRole === "viewer" || linkedinRole === "editor",
      });
      setReady(true);
    });
    return () => listener?.data.subscription.unsubscribe();
  }, [queryClient]);

  if (!ready) return null;
  if (!signedIn) return <Navigate to="/" replace state={{ contact: location.pathname === "/contactos" ? location.search : null }} />;
  return (
    <CRMLayout showNotificationSettings={isAdmin}>
      {crmSession && <button type="button" onClick={() => void crmSession.auth.signOut()}>Cerrar sesión</button>}
      <Outlet context={dashboardAccess} />
    </CRMLayout>
  );
}
