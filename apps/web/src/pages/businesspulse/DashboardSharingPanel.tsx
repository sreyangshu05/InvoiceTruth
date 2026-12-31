import React, { useState } from 'react';

export interface ShareEntry {
  role: string;
  permission: 'view' | 'edit';
}

interface DashboardSharingPanelProps {
  dashboardId: string;
  initialShares?: ShareEntry[];
  drillDownDashboardId?: string;
  onSaveShares?: (shares: ShareEntry[]) => void;
  onDrillDown?: (dashboardId: string) => void;
}

export const DashboardSharingPanel: React.FC<DashboardSharingPanelProps> = ({
  dashboardId,
  initialShares = [],
  drillDownDashboardId,
  onSaveShares,
  onDrillDown,
}) => {
  const [shares, setShares] = useState<ShareEntry[]>(initialShares);
  const [roleInput, setRoleInput] = useState('');
  const [permission, setPermission] = useState<'view' | 'edit'>('view');

  const addShare = () => {
    const trimmed = roleInput.trim();
    if (!trimmed) return;
    const next = [...shares.filter((s) => s.role !== trimmed), { role: trimmed, permission }];
    setShares(next);
    setRoleInput('');
    onSaveShares?.(next);
  };

  const removeShare = (role: string) => {
    const next = shares.filter((s) => s.role !== role);
    setShares(next);
    onSaveShares?.(next);
  };

  return (
    <section aria-label="Dashboard Sharing" data-dashboard-id={dashboardId}>
      <h3>Sharing &amp; Access</h3>
      <div>
        <input
          type="text"
          value={roleInput}
          onChange={(e) => setRoleInput(e.target.value)}
          placeholder="Role name (e.g. finance_manager)"
          aria-label="Role name"
        />
        <select
          value={permission}
          onChange={(e) => setPermission(e.target.value as 'view' | 'edit')}
          aria-label="Permission level"
        >
          <option value="view">View</option>
          <option value="edit">Edit</option>
        </select>
        <button type="button" onClick={addShare}>
          Add Role
        </button>
      </div>
      <ul>
        {shares.map((entry) => (
          <li key={entry.role}>
            <span>
              {entry.role} ({entry.permission})
            </span>
            <button type="button" onClick={() => removeShare(entry.role)}>
              Remove
            </button>
          </li>
        ))}
      </ul>
      {drillDownDashboardId && (
        <button
          type="button"
          onClick={() => onDrillDown?.(drillDownDashboardId)}
        >
          Open Drill-Down Dashboard
        </button>
      )}
    </section>
  );
};
