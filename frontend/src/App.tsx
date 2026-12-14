import { Suspense, lazy, useEffect } from "react";
import { Route, Routes } from "react-router-dom";
import RequireRole from "./components/RequireRole";
import Landing from "./pages/Landing";
import { useAuthStore } from "./store/authStore";

const AdminConsole = lazy(() => import("./pages/AdminConsole"));
const BankConsole = lazy(() => import("./pages/BankConsole"));
const BankCustomerDetail = lazy(() => import("./pages/BankCustomerDetail"));
const Confirmation = lazy(() => import("./pages/Confirmation"));
const CustomerDashboard = lazy(() => import("./pages/CustomerDashboard"));
const ReviewSubmission = lazy(() => import("./pages/ReviewSubmission"));
const SubmitKyc = lazy(() => import("./pages/SubmitKyc"));
const VerifierConsole = lazy(() => import("./pages/VerifierConsole"));

const App = () => {
  const restoreSession = useAuthStore((s) => s.restoreSession);

  useEffect(() => {
    restoreSession();
  }, [restoreSession]);

  return (
    <Suspense fallback={<div className="p-8 text-center">Loading...</div>}>
      <Routes>
      <Route path="/" element={<Landing />} />
      <Route
        path="/kyc"
        element={
          <RequireRole roles={["USER"]}>
            <SubmitKyc />
          </RequireRole>
        }
      />
      <Route
        path="/kyc/submitted"
        element={
          <RequireRole roles={["USER"]}>
            <Confirmation />
          </RequireRole>
        }
      />
      <Route
        path="/dashboard"
        element={
          <RequireRole roles={["USER"]}>
            <CustomerDashboard />
          </RequireRole>
        }
      />
      <Route
        path="/verifier"
        element={
          <RequireRole roles={["VERIFIER"]}>
            <VerifierConsole />
          </RequireRole>
        }
      />
      <Route
        path="/verifier/submissions/:id"
        element={
          <RequireRole roles={["VERIFIER"]}>
            <ReviewSubmission />
          </RequireRole>
        }
      />
      <Route
        path="/bank"
        element={
          <RequireRole roles={["BANK"]}>
            <BankConsole />
          </RequireRole>
        }
      />
      <Route
        path="/bank/customers/:address"
        element={
          <RequireRole roles={["BANK"]}>
            <BankCustomerDetail />
          </RequireRole>
        }
      />
      <Route
        path="/admin"
        element={
          <RequireRole roles={["ADMIN"]}>
            <AdminConsole />
          </RequireRole>
        }
      />
      </Routes>
    </Suspense>
  );
};

export default App;
