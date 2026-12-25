import { Link } from "react-router";
import { useCurrentOrganization } from "../../features/organization/context";
import { roleNames } from "../../features/organization/members/members.types";
import { ThemeSwitcher } from "../../features/profile/theme/ThemeSwitcher";
import { ProfileForm, PasswordForm } from "../../features/profile/current/ProfileForms";
import { AuditLog } from "../../features/organization/settings/AuditLog";
import { OrganizationForm } from "../../features/organization/settings/OrganizationForm";
import { Icon } from "../../shared/ui/Icon/Icon";
import styles from "./SettingsPage.module.css";

export function SettingsPage() {
  const { selectedOrganization, role, error, isLoading, reloadOrganizations } = useCurrentOrganization();

  return (
    <section className={styles.page}>
      <header className="page-heading">
        <div><h1>Настройки</h1><p>Оформление и параметры организации</p></div>
        <Link to="/profile" className="secondary"><Icon name="profile" size={18} />Профиль</Link>
      </header>
      <div className="stack">
        <section className="panel padded">
          <div className="panel-heading">
            <div><h2>Оформление</h2><p>Выбор сохранится в этом браузере.</p></div>
          </div>
          <ThemeSwitcher showOptions />
        </section>
        <section className="panel padded">
          <div className="panel-heading">
            <h2>Организация</h2>
            <Link to="/organizations/create" className="text-button"><Icon name="plus" size={17} />Создать организацию</Link>
          </div>
          {isLoading ? <p role="status">Загружаем организации…</p> :
            error ? <p role="alert" className="form-error">{error}</p> : selectedOrganization ? (
            role === "owner" ? <div className="stack">
              <p className="muted">{selectedOrganization.slug} · Владелец</p>
              <OrganizationForm key={selectedOrganization.id} organization={selectedOrganization} />
            </div> : <dl className={styles.list}>
              <dt>Название</dt><dd>{selectedOrganization.name}</dd>
              <dt>Короткий адрес</dt><dd>{selectedOrganization.slug}</dd>
              <dt>Ваша роль</dt><dd>{role ? roleNames[role] : "—"}</dd>
              <dt>Базовая валюта</dt><dd>{selectedOrganization.base_currency}</dd>
              <dt>Часовой пояс</dt><dd>{selectedOrganization.timezone}</dd>
              <dt>Язык</dt><dd>{selectedOrganization.language === "ru" ? "Русский" : selectedOrganization.language}</dd>
            </dl>
          ) : <p className="muted">У вас пока нет организаций.</p>}
          <button type="button" className="text-button" onClick={reloadOrganizations}>
            <Icon name="refresh" size={16} />Обновить список организаций
          </button>
        </section>
        {selectedOrganization && role === "owner" && <AuditLog key={selectedOrganization.id} organization={selectedOrganization} />}
      </div>
    </section>
  );
}

export function ProfilePage() {
  const { user } = useCurrentOrganization();
  return (
    <section className={styles.page}>
      <header className="page-heading">
        <h1>Профиль</h1>
        <Link to="/settings" className="secondary"><Icon name="settings" size={18} />Настройки</Link>
      </header>
      <div className="stack">
        <section className="panel padded">
          <div className="panel-heading"><h2>Личные данные</h2></div>
          <dl className={styles.list}>
            <dt>ID пользователя</dt><dd>{user.id}</dd>
            <dt>Рабочая почта</dt><dd>{user.email}</dd>
          </dl>
          <div className="stack">
            <p className="muted">Чтобы вступить в команду, передайте свой ID владельцу организации.</p>
            <ProfileForm />
          </div>
        </section>
        <PasswordForm />
      </div>
    </section>
  );
}
