import { useState } from "react";

import styles from "./OrganizationSwitcher.module.css";

import {
  useCurrentOrganization,
} from "../context";


export function OrganizationSwitcher() {
  const [isOpen, setIsOpen] = useState(false);

  const {
    organizations,
    selectedOrganization,
    isLoading,
    error,
    selectOrganization,
  } = useCurrentOrganization();

  function handleOrganizationSelect(
    organizationId: number,
  ) {
    selectOrganization(organizationId);
    setIsOpen(false);
  }

  if (isLoading) {
    return (
      <div className={styles.wrapper}>
        <button
          className={styles.button}
          type="button"
          disabled
        >
          Загрузка организаций...
        </button>
      </div>
    );
  }

  if (error) {
    return (
      <div className={styles.wrapper}>
        <button
          className={styles.button}
          type="button"
          disabled
        >
          Ошибка загрузки
        </button>
      </div>
    );
  }

  return (
    <div className={styles.wrapper}>
      <button
        className={styles.button}
        type="button"
        aria-expanded={isOpen}
        disabled={organizations.length === 0}
        onClick={() => setIsOpen((current) => !current)}
      >
        {/*
          aria-expanded сообщает браузеру и экранным дикторам,
          открыто выпадающее меню или закрыто.
        */}
        <span className={styles.icon}>
          ▦
        </span>

        <span className={styles.name}>
          {selectedOrganization?.name ??
            "Организаций нет"}
        </span>

        <span className={styles.chevron}>
          ⌄
        </span>
      </button>

      {isOpen && (
        <div className={styles.menu}>
          {organizations.map(
            (organization) => (
              <button
                key={organization.id}
                type="button"
                onClick={() =>
                  handleOrganizationSelect(
                    organization.id,
                  )
                }
              >
                {organization.name}
              </button>
            ),
          )}
        </div>
      )}
    </div>
  );
}
