import React from 'react';
import { InfoTip } from '../ui/primitives';

/** One-line guidance notice. */
export const DisclaimerBanner: React.FC = () => {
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
    </div>
  );
};
