import { useNavigate } from "react-router";
import { useCurrentOrganization } from "../../features/organization/context";
import { CreateOrganizationForm } from "../../features/organization/create";
import type { Organization } from "../../entities/organization/organization.types";
import { LoadState } from "../../shared/ui/LoadState/LoadState";
import styles from "./CreateOrganizationPage.module.css";

export function CreateOrganizationPage() {
  const { addOrganization, isLoading, error, reloadOrganizations } = useCurrentOrganization();
  const navigate = useNavigate();

  if (isLoading || error) return <LoadState error={error} reload={reloadOrganizations} />;

  function handleCreated(organization: Organization) {
    addOrganization(organization);
    navigate("/dashboard", { replace: true });
  }

  return (
    <section className={styles.page}>
      <header className="page-heading">
        <div>
          <h1>Новая организация</h1>
          <p>У каждой организации свой список участников и датасетов.</p>
        </div>
      </header>
      <div className="panel padded">
        <CreateOrganizationForm onCreated={handleCreated} />
      </div>
      <p className={styles.note}>
        Вы станете владельцем организации. По умолчанию используются рубли,
        московское время и русский язык.
      </p>
    </section>
  );
}
