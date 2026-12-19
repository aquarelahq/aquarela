import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ProjectView } from "./App";
import { Home } from "./Home";
import { ProjectScope } from "./ProjectScope";
import { useRoute } from "./route";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/jetbrains-mono/latin-400.css";
import "@fontsource/jetbrains-mono/latin-500.css";
import "./styles.css";

function App() {
  const path = useRoute();
  const match = /^\/projects\/([^/]+)(?:\/images\/([^/]+))?\/?$/.exec(path);
  if (match?.[1] && match[2]) return <ProjectView key={match[1]} projectId={match[1]} imageId={match[2]} />;
  if (match?.[1]) return <ProjectScope key={match[1]} projectId={match[1]} />;
  return <Home />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
