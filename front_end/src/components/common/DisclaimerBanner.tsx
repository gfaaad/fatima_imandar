import React from 'react';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { InfoTip } from '../ui/primitives';

interface Props {
  countryCode?: string;
}

const confidenceLabel = (score: number) => (score >= 85 ? 'high' : score >= 65 ? 'moderate' : 'low');

/** One-line guidance notice with the country's data-confidence score. */
export const DisclaimerBanner: React.FC<Props> = ({ countryCode = 'SG' }) => {
  const data = COUNTRIES_DATA[countryCode] || COUNTRIES_DATA['SG'];
  const score = data.dataConfidenceScore;

  return (
    <div className="ds-disclaimer">
      <span>
        Guidance only — not a substitute for professional legal, tax or immigration advice.
        <InfoTip label="About this guidance">
          <p>
            ARGUS combines official government records with estimated financial models. Figures are indicative and
            should be confirmed with qualified advisers before you act on them.
          </p>
        </InfoTip>
      </span>
      <span>
        Data confidence for {data.name}:{' '}
        <span className="ds-strong ds-num">{score}%</span> ({confidenceLabel(score)})
      </span>
    </div>
  );
};
