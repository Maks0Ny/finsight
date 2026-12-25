import { useState } from "react";
import { useOutletContext } from "react-router";
import { formatDate } from "../../entities/dataset/dataset.format";
import type { Organization } from "../../entities/organization/organization.types";
import { useCurrentOrganization } from "../../features/organization/context";
import { AddMemberForm, roleNames } from "../../features/organization/members";
import { MemberActions } from "../../features/organization/members/MemberActions";
import { Icon } from "../../shared/ui/Icon/Icon";
import styles from "./TeamPage.module.css";

export function TeamPage() {
  const organization = useOutletContext<Organization>();
  const { user, members, role, membersError, membersLoading, reloadMembers } = useCurrentOrganization();
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState("");
  const [query, setQuery] = useState("");

  const visible = members.filter(member =>
    `${member.name} ${member.second_name} ${member.user_id}`.toLowerCase().includes(query.trim().toLowerCase()),
  );

  function handleAdded(name: string) {
    setAdding(false);
    setQuery("");
    setMessage(`${name} теперь в команде`);
    reloadMembers();
  }

  return (
    <section>
      <header className="page-heading">
        <div>
          <h1>Команда</h1>
          <p>Участники организации «{organization.name}» и их права доступа</p>
        </div>
        {role === "owner" && !adding && (
          <button type="button" className="primary" onClick={() => { setMessage(""); setAdding(true); }}>
            <Icon name="plus" />Добавить участника
          </button>
        )}
      </header>
      <div className="stack">
        {adding && role === "owner" && (
          <AddMemberForm organizationId={organization.id} onAdded={handleAdded} onCancel={() => setAdding(false)} />
        )}
        {message && <p className="success-message" role="status">{message}</p>}
        <section className="panel padded">
          {membersLoading ? <p role="status">Загружаем участников…</p> : membersError ? (
            <div className="empty-state">
              <p role="alert">{membersError}</p>
              <button type="button" className="secondary" onClick={reloadMembers}>Повторить</button>
            </div>
          ) : (
            <>
              <div className="panel-heading">
                <h2>Участники · {members.length}</h2>
                <input type="search" className={styles.search} placeholder="Имя или ID" aria-label="Поиск по имени или ID"
                  value={query} onChange={event => setQuery(event.target.value)} />
              </div>
              {visible.length === 0 && <p className="empty-state">Участники не найдены</p>}
              {visible.map(member => (
                <div key={member.user_id} className={styles.member}>
                  <span className={styles.avatar} aria-hidden="true">{member.name[0]}{member.second_name[0]}</span>
                  <div className={styles.information}>
                    <strong>{member.name} {member.second_name}{member.user_id === user.id && " (вы)"}</strong>
                    <p className="muted">ID {member.user_id} · В команде с {formatDate(member.joined_at, organization.timezone).split(",")[0]}</p>
                  </div>
                  {role === "owner" && member.role !== "owner" ?
                    <MemberActions member={member} organizationId={organization.id} onChanged={text => {
                      setMessage(text);
                      reloadMembers();
                    }} /> : <span className="tag">{roleNames[member.role]}</span>}
                </div>
              ))}
            </>
          )}
        </section>
        <p className="muted">
          Наблюдатели просматривают данные. Аналитики также могут загружать файлы,
          запускать эксперименты и скачивать отчёты. Владелец управляет составом команды.
        </p>
      </div>
    </section>
  );
}
