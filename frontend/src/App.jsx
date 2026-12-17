import { AppShell } from "./components/layout/AppShell";
import { AppProvider, useApp } from "./context/AppContext";
import { ChatPage } from "./pages/ChatPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { SettingsPage } from "./pages/SettingsPage";

function ActiveScreen() {
  const { activeTab } = useApp();
  if (activeTab === "documents") return <DocumentsPage />;
  if (activeTab === "settings") return <SettingsPage />;
  return <ChatPage />;
}

export default function App() {
  return (
    <AppProvider>
      <AppShell>
        <ActiveScreen />
      </AppShell>
    </AppProvider>
  );
}
