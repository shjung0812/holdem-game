import { useState } from 'react';

export default function AutoStartToggle({ enabled, isHost, onChange }) {
  const [saving, setSaving] = useState(false);

  async function toggle() {
    if (!isHost || saving) return;
    setSaving(true);
    try {
      await onChange(!enabled);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="auto-start-setting">
      <button type="button" role="switch" aria-checked={enabled} onClick={toggle} disabled={!isHost || saving}>
        <span className="auto-start-track" aria-hidden="true"><span /></span>
        자동 시작 {enabled ? '켜짐' : '꺼짐'}
      </button>
      {!isHost && <span className="auto-start-owner">호스트 설정</span>}
    </div>
  );
}
