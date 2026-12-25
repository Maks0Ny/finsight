import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "../styles/variables.css";
import "../styles/global.css";
import "../styles/auth.css";
import { App } from "./app/App";

document.documentElement.dataset.theme =
  localStorage.getItem("theme") === "light" ? "light" : "dark";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
