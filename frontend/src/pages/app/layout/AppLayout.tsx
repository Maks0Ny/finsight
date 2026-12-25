import { useEffect, useState } from "react";
import { Link, Outlet, useLocation } from "react-router";
import { OrganizationProvider, useCurrentOrganization } from "../../../features/organization/context";
import { useProfile } from "../../../features/profile/current";
import { useUserMenu } from "../../../features/profile/user-menu/useUserMenu";
import { getAccessToken } from "../../../shared/api/authTokens";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { AppHeader } from "../components/header/AppHeader";
import { AppSidebar } from "../components/sidebar/AppSidebar";
import styles from "./AppLayout.module.css";

export function AppLayout() {
  const { user, setUser, error, reload } = useProfile();
  const { logout } = useUserMenu();
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();

  useEffect(() => {
    // Учитываем выход из запомненного аккаунта в другой вкладке.
    function checkSession() {
      if (!getAccessToken()) window.location.replace("/login");
    }
    window.addEventListener("storage", checkSession);
    return () => window.removeEventListener("storage", checkSession);
  }, []);

  useEffect(() => {
    setMenuOpen(false);
    window.scrollTo(0, 0);
  }, [pathname]);

  if (!user) {
    return (
      <main className="empty-state">
        {error ? (
          <>
            <p role="alert">{error}</p>
            <div className="actions">
              <button type="button" className="primary" onClick={reload}>Повторить</button>
              <button type="button" className="secondary" onClick={logout}>Выйти</button>
            </div>
          </>
        ) : <p role="status">Загружаем профиль…</p>}
      </main>
    );
  }

  return (
    <OrganizationProvider user={user} updateUser={setUser}>
      <div className={styles.app} onKeyDown={event => {
        if (event.key === "Escape") setMenuOpen(false);
      }}>
        <AppHeader menuOpen={menuOpen} onToggleMenu={() => setMenuOpen(open => !open)} />
        <div className={styles.body}>
          <AppSidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
          <main className={styles.content}>
            <Outlet />
          </main>
        </div>
      </div>
    </OrganizationProvider>
  );
}

// Профиль, настройки и создание организации доступны даже новому пользователю.
// Остальные страницы монтируются только с проверенной организацией.
export function OrganizationLayout() {
  const { selectedOrganization, error, isLoading, reloadOrganizations } = useCurrentOrganization();

  if (isLoading) return <p className="empty-state" role="status">Загружаем организации…</p>;

  if (error) {
    return (
      <section className="panel empty-state">
        <p role="alert">{error}</p>
        <button className="secondary" type="button" onClick={reloadOrganizations}>Повторить</button>
      </section>
    );
  }

  if (!selectedOrganization) {
    return (
      <section className={`panel empty-state ${styles.welcome}`}>
        <span className={styles.symbol}><Icon name="organization" size={36} /></span>
        <h1>Создайте первую организацию</h1>
        <p>В ней можно загружать выписки, анализировать операции и добавлять коллег.</p>
        <Link className="primary" to="/organizations/create">
          <Icon name="plus" /> Создать организацию
        </Link>
        <div className={styles.join}>
          <p>Если вас добавляют в команду, передайте владельцу свой ID из <Link to="/profile">профиля</Link>.</p>
          <button type="button" className="text-button" onClick={reloadOrganizations}>
            <Icon name="refresh" size={16} /> Обновить список
          </button>
        </div>
      </section>
    );
  }

  if (selectedOrganization.status !== "active") {
    return (
      <section className="panel empty-state">
        <h1>Организация неактивна</h1>
        <p>Выберите другую организацию в верхнем меню или создайте новую.</p>
        <Link to="/organizations/create" className="primary">Создать организацию</Link>
      </section>
    );
  }

  // При смене организации очищаем локальные формы, выбранные файлы и фильтры.
  return <Outlet key={selectedOrganization.id} context={selectedOrganization} />;
}
