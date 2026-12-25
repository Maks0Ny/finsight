import { useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { useCurrentOrganization } from "../context";
import styles from "./OrganizationSwitcher.module.css";

export function OrganizationSwitcher() {
  const [isOpen, setIsOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const {
    organizations, selectedOrganization, isLoading, error, selectOrganization, reloadOrganizations,
  } = useCurrentOrganization();

  function handleOrganizationSelect(organizationId: number) {
    setIsOpen(false);
    if (selectedOrganization?.id === organizationId) return;
    selectOrganization(organizationId);
    // В другой организации нельзя оставаться на карточке предыдущего датасета.
    if (location.pathname.startsWith("/datasets/")) navigate("/datasets");
    else if (location.search) navigate(location.pathname, { replace: true });
  }

  function handleCreateOrganization() {
    setIsOpen(false);
    navigate("/organizations/create");
  }

  if (isLoading || error) {
    return (
      <button className={styles.button} type="button" disabled={isLoading} onClick={reloadOrganizations}>
        <span className={styles.name}>{isLoading ? "Загрузка…" : "Обновить список"}</span>
        {error && <Icon name="refresh" size={16} />}
      </button>
    );
  }

  return (
    <div className={styles.wrapper}
      onBlur={event => {
        if (!event.currentTarget.contains(event.relatedTarget)) setIsOpen(false);
      }}
      onKeyDown={event => {
        if (event.key === "Escape") {
          setIsOpen(false);
          event.currentTarget.querySelector("button")?.focus();
        }
      }}>
      <button className={styles.button} type="button" aria-expanded={isOpen}
        aria-label={`Организация, ${selectedOrganization?.name ?? "не выбрана"}`}
        onClick={() => setIsOpen(current => !current)}>
        <Icon name="organization" size={18} />
        <span className={styles.name}>{selectedOrganization?.name ?? "Нет организаций"}</span>
        <Icon name="down" size={16} />
      </button>
      {isOpen && (
        <div className={styles.menu}>
          {organizations.length === 0 && <p>У вас пока нет организаций</p>}
          <div className={styles.list}>
            {organizations.map(organization => (
              <button key={organization.id} type="button"
                aria-pressed={organization.id === selectedOrganization?.id}
                onClick={() => handleOrganizationSelect(organization.id)}>
                <span>{organization.name}<small>{organization.slug}</small></span>
                {organization.id === selectedOrganization?.id && <Icon name="check" size={18} />}
              </button>
            ))}
          </div>
          <button className={styles.create} type="button" onClick={handleCreateOrganization}>
            <Icon name="plus" size={18} /> Создать организацию
          </button>
        </div>
      )}
    </div>
  );
}
