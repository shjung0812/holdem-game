import { useEffect, useState } from 'react';
import { normalizeSponsor } from '../sponsor.js';
import './sponsor-mark.css';

export default function SponsorMark({ sponsor }) {
  const data = normalizeSponsor(sponsor);
  const [failedLogo, setFailedLogo] = useState(false);
  useEffect(() => setFailedLogo(false), [data?.logo, data?.name]);
  if (!data) return null;
  const showLogo = data.logo && !failedLogo;
  return <div className="sponsor-mark" role="img" aria-label={`${data.label || '스폰서'}: ${data.name}`}>
    {data.label && <span className="sponsor-label">{data.label}</span>}
    {showLogo
      ? <img src={data.logo} alt="" onError={() => setFailedLogo(true)} />
      : <span className="sponsor-name">{data.name}</span>}
  </div>;
}
