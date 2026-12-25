import { type FormEvent, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { useLogin } from "./useLogin";
import { validateLoginForm } from "./login.validation";
import type { LoginFormValues } from "./login.types";
import styles from "./LoginForm.module.css";

export function LoginForm() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, isLoading, error: requestError } = useLogin();
  const [validationError, setValidationError] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const registeredEmail = location.state?.registeredEmail;
  const expired = new URLSearchParams(location.search).has("expired");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const values: LoginFormValues = {
      email: String(formData.get("email")).trim(),
      password: String(formData.get("password")),
      remember: formData.get("remember") === "on",
    };

    const validationResult = validateLoginForm(values);
    setValidationError(validationResult || "");
    if (validationResult || isLoading) return;

    const { email, password, remember } = values;
    const tokens = await login({ email, password }, remember);
    if (tokens) navigate(location.state?.from || "/dashboard", { replace: true });
  }

  return (
    <section className={`auth-panel ${styles.panel}`}>
      <header>
        <h1>Вход в FinSight</h1>
        <p>Войдите в рабочее пространство</p>
      </header>
      <form onSubmit={handleSubmit}>
        {registeredEmail && <p className="success-message" role="status">Аккаунт создан. Введите пароль для входа.</p>}
        {location.state?.passwordChanged &&
          <p className="success-message" role="status">Пароль изменён. Войдите с новым паролем.</p>}
        {expired && <p className="notice" role="status">Сессия истекла. Войдите снова.</p>}
        {location.state?.logoutFailed && (
          <p className="notice" role="status">Вы вышли на этом устройстве. Сервер не подтвердил завершение сессии.</p>
        )}
        <label className="field" htmlFor="login_email_input">
          Рабочая почта
          <input
            id="login_email_input"
            type="email"
            name="email"
            placeholder="name@company.ru"
            autoComplete="email"
            defaultValue={registeredEmail ?? location.state?.email}
            maxLength={100}
            required
          />
        </label>
        <div className="field">
          <label htmlFor="login_password_input">Пароль</label>
          <div className={styles.password}>
            <input
              id="login_password_input"
              type={showPassword ? "text" : "password"}
              name="password"
              placeholder="Введите пароль"
              autoComplete="current-password"
              required
            />
            <button type="button" className="icon-button" aria-label={showPassword ? "Скрыть пароль" : "Показать пароль"}
              onClick={() => setShowPassword(value => !value)}>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
                <path d="M2 12Q12 -3 22 12Q12 27 2 12Z" />
                <circle cx="12" cy="12" r="3" />
                {showPassword && <path d="M3 3L21 21" />}
              </svg>
            </button>
          </div>
        </div>
        <label className={styles.remember}>
          <input type="checkbox" name="remember" /> Запомнить меня
        </label>
        <FormError message={validationError || requestError} />
        <button className="primary" type="submit" disabled={isLoading}>
          {isLoading ? "Входим…" : "Войти"}
        </button>
      </form>
      <p className={styles.footer}>
        Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
      </p>
    </section>
  );
}
