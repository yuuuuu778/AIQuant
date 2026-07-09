import { useState } from "react";

import { Layout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { ExperimentLab } from "./pages/ExperimentLab";

export default function App() {
  const [activePage, setActivePage] = useState<"dashboard" | "lab">("dashboard");

  return (
    <Layout activePage={activePage} onNavigate={setActivePage}>
      {activePage === "dashboard" ? <Dashboard /> : <ExperimentLab />}
    </Layout>
  );
}

