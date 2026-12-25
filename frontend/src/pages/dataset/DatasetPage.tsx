import { useState } from "react";
import { useOutletContext, useSearchParams } from "react-router";
import type { Organization } from "../../entities/organization/organization.types";
import { DatasetList } from "../../features/dataset/list";
import { UploadDataset } from "../../features/dataset/upload";
import { useCurrentOrganization } from "../../features/organization/context";
import styles from "./DatasetPage.module.css";

export function DatasetPage() {
  const organization = useOutletContext<Organization>();
  const { role, membersLoading, membersError, reloadMembers } = useCurrentOrganization();
  const [refreshKey, setRefreshKey] = useState(0);
  const [, setParams] = useSearchParams();

  function refreshDatasetList() {
    setRefreshKey(key => key + 1);
    setParams({}, { replace: true });
  }

  return (
    <section className={styles.page}>
      <header className="page-heading">
        <div>
          <h1>Датасеты</h1>
          <p>Файлы и результаты импорта организации «{organization.name}»</p>
        </div>
      </header>
      <div className="stack">
        {membersLoading ? <p className="muted" role="status">Проверяем права…</p> :
          membersError ? <p className="form-error">{membersError} <button type="button" onClick={reloadMembers}>Повторить</button></p> :
          role === "owner" || role === "analyst" ?
            <UploadDataset organizationId={organization.id} onUploaded={refreshDatasetList} /> :
            <p className="notice">Загружать файлы могут владелец и аналитики организации.</p>}
        <DatasetList organizationId={organization.id} refreshKey={refreshKey} />
      </div>
    </section>
  );
}
