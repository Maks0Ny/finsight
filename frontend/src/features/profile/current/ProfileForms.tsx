import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { useCurrentOrganization } from "../../organization/context";
import { clearAuthTokens } from "../../../shared/api/authTokens";
import { getRequestError } from "../../../shared/api/useRequest";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { changePassword, updateProfile } from "./profile.api";

export function ProfileForm() {
  const { user, updateUser, reloadMembers } = useCurrentOrganization();
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name")).trim();
    const second_name = String(form.get("second_name")).trim();
    const middle_name = String(form.get("middle_name")).trim() || null;
    setSaved(false);
    if (!name || !second_name) return setError("Введите имя и фамилию");
    setBusy(true);
    setError("");
    try {
      updateUser(await updateProfile({ name, second_name, middle_name }));
      reloadMembers();
      setSaved(true);
    } catch (reason) {
      setError(getRequestError(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="stack" onSubmit={submit} onChange={() => setSaved(false)}>
      <div className="form-fields">
        <label className="field">Фамилия
          <input name="second_name" defaultValue={user.second_name} maxLength={50} required autoComplete="family-name" />
        </label>
        <label className="field">Имя
          <input name="name" defaultValue={user.name} maxLength={50} required autoComplete="given-name" />
        </label>
        <label className="field">Отчество
          <input name="middle_name" defaultValue={user.middle_name || ""} maxLength={50} autoComplete="additional-name" />
        </label>
      </div>
      <FormError message={error} />
      <div className="actions">
        <button type="submit" className="primary" disabled={busy}>Сохранить профиль</button>
        {saved && <span className="positive" role="status">Данные обновлены</span>}
      </div>
    </form>
  );
}

export function PasswordForm() {
  const { user } = useCurrentOrganization();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const current = String(form.get("current_password"));
    const next = String(form.get("new_password"));
    if (next !== form.get("confirm")) return setError("Новые пароли не совпадают");
    if (current === next) return setError("Новый пароль должен отличаться от текущего");
    setBusy(true);
    setError("");
    try {
      await changePassword(current, next);
      clearAuthTokens();
      navigate("/login", { replace: true, state: { email: user.email, passwordChanged: true } });
    } catch (reason) {
      setError(getRequestError(reason));
      setBusy(false);
    }
  }

  return (
    <section className="panel padded">
      <header className="panel-heading">
        <div><h2>Смена пароля</h2><p>Потребуется заново войти на всех устройствах.</p></div>
      </header>
      <form className="stack" onSubmit={submit}>
        <input hidden readOnly name="username" value={user.email} autoComplete="username" />
        <div className="form-fields">
          <label className="field">Текущий пароль
            <input name="current_password" type="password" maxLength={100} required autoComplete="current-password" />
          </label>
          <label className="field">Новый пароль
            <input name="new_password" type="password" minLength={8} maxLength={100} placeholder="От 8 символов" required autoComplete="new-password" />
          </label>
          <label className="field">Подтвердите пароль
            <input name="confirm" type="password" minLength={8} maxLength={100} required autoComplete="new-password" />
          </label>
        </div>
        <FormError message={error} />
        <div className="actions"><button type="submit" className="secondary" disabled={busy}>Изменить пароль</button></div>
      </form>
    </section>
  );
}
