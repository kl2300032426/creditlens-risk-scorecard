import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import RequireRole from "./RequireRole";
import Approach from "./pages/Approach";
import CustomerCheck from "./pages/CustomerCheck";
import EmployeeAssess from "./pages/EmployeeAssess";
import EmployeeDashboard from "./pages/EmployeeDashboard";
import EmployeePredictions from "./pages/EmployeePredictions";
import Explainability from "./pages/Explainability";
import Fairness from "./pages/Fairness";
import Login from "./pages/Login";
import PredictionDetail from "./pages/PredictionDetail";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import Signup from "./pages/Signup";
import Welcome from "./pages/Welcome";

const employee = (page) => <RequireRole role="employee">{page}</RequireRole>;
const customer = (page) => <RequireRole role="customer">{page}</RequireRole>;

function App() {
  return (
    <HashRouter>
      <Routes>
        <Route path="/" element={<Welcome />} />
        <Route path="/approach/:topic?" element={<Approach />} />
        <Route path="/employee-login" element={<Login role="employee" />} />
        <Route path="/employee-signup" element={<Signup role="employee" />} />
        <Route path="/customer-login" element={<Login role="customer" />} />
        <Route path="/customer-signup" element={<Signup role="customer" />} />

        <Route path="/employee-dashboard" element={employee(<EmployeeDashboard />)} />
        <Route path="/employee-assess" element={employee(<EmployeeAssess />)} />
        <Route path="/employee-predictions" element={employee(<EmployeePredictions />)} />
        <Route path="/employee-predictions/:id" element={employee(<PredictionDetail />)} />
        <Route path="/employee-explainability/:id?" element={employee(<Explainability />)} />
        <Route path="/employee-fairness" element={employee(<Fairness />)} />
        <Route path="/employee-reports" element={employee(<Reports />)} />
        <Route path="/employee-settings" element={employee(<Settings />)} />

        <Route path="/customer-dashboard" element={customer(<CustomerCheck />)} />
        <Route path="/customer-settings" element={customer(<Settings />)} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </HashRouter>
  );
}

export default App;
