import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { SiteData } from "./SiteData";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <SiteData>
      <App />
    </SiteData>
  </StrictMode>,
);
