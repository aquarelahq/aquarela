import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ProjectView } from "./App";
import { Home } from "./Home";
import { useRoute } from "./route";
import "./styles.css";

function App() {
  const path = useRoute();
  const match = /^\/projects\/([^/]+)\/?$/.exec(path);
  if (match?.[1]) return <ProjectView key={match[1]} projectId={match[1]} />;
  return <Home />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
