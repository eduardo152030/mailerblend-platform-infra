import { useEffect, useRef, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import CRMLayout from "@/components/CRMLayout";
import { crmSession } from "@/lib/crm-session";

export default function CRMPrivateLayout() {
  const [signedIn, setSignedIn] = useState(!crmSession);
  const location = useLocation();
  const [isAdmin, setIsAdmin] = useState(false);
  const [dashboardAccess, setDashboardAccess] = useState({
    formEntriesWrite: !crmSession,
    expenses: !crmSession,
    linkedin: !crmSession,
  });
  const [ready, setReady] = useState(!crmSession);
  const queryClient = useQueryClient();
  const previousIdentity = useRef<string>();
  const [identity, setIdentity] = useState("");

  useEffect(() => {
    const listener = crmSession?.auth.onAuthStateChange((_event, session) => {
      setSignedIn(Boolean(session));
      const metadata = session?.user.app_metadata;
      const admin = metadata?.crm_role === "admin";
      const linkedinRole = metadata?.project_roles?.linkedin_sourcing;
      const nextIdentity = JSON.stringify([
        session?.user.id, metadata?.crm_role, metadata?.project_roles, metadata?.expense_roles,
      ]);
      if (previousIdentity.current !== nextIdentity) {
        queryClient.clear();
        previousIdentity.current = nextIdentity;
        setIdentity(nextIdentity);
      }
      setIsAdmin(admin);
      setDashboardAccess({
        formEntriesWrite: admin || metadata?.project_roles?.form_entries === "editor",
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
  if (!signedIn) return <Navigate to="/" replace state={{
    contact: location.pathname === "/contactos" ? location.search : null,
    manual: location.pathname === "/como-funciona",
  }} />;
  return (
    <CRMLayout showNotificationSettings={isAdmin}>
      {crmSession && <button type="button" onClick={() => void crmSession.auth.signOut()}>Cerrar sesión</button>}
      <Outlet key={identity} context={dashboardAccess} />
    </CRMLayout>
  );
}
