import { createContext, useContext, useState, type ReactNode } from "react";
import { Icon } from "../../../shared/ui/Icon/Icon";

type Theme = "light" | "dark";
type ThemeContextValue = { theme: Theme; changeTheme: (theme: Theme) => void };

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(
    document.documentElement.dataset.theme === "light" ? "light" : "dark",
  );

  function changeTheme(value: Theme) {
    document.documentElement.dataset.theme = value;
    localStorage.setItem("theme", value);
    setTheme(value);
  }

  return (
    <ThemeContext.Provider value={{ theme, changeTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function ThemeSwitcher({ showOptions = false }: { showOptions?: boolean }) {
  const context = useContext(ThemeContext);
  if (!context) throw new Error("ThemeSwitcher должен использоваться внутри ThemeProvider");
  const { theme, changeTheme } = context;
  const dark = theme === "dark";

  if (showOptions) {
    return (
      <div className="actions" role="group" aria-label="Тема оформления">
        <button className={dark ? "primary" : "secondary"} type="button" aria-pressed={dark}
          onClick={() => changeTheme("dark")}><Icon name="moon" /> Тёмная</button>
        <button className={dark ? "secondary" : "primary"} type="button" aria-pressed={!dark}
          onClick={() => changeTheme("light")}><Icon name="sun" /> Светлая</button>
      </div>
    );
  }

  const label = dark ? "Включить светлую тему" : "Включить тёмную тему";
  return (
    <button className="icon-button" type="button" aria-label={label} title={label}
      onClick={() => changeTheme(dark ? "light" : "dark")}>
      <Icon name={dark ? "sun" : "moon"} size={21} />
    </button>
  );
}
