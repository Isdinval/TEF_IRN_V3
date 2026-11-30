import React from 'react';
import {Composition} from 'remotion';
import {Retro, RetroProps} from './Retro';

const empty = {frames: 1, framesPerBeat: 19.5, bands: [Array(16).fill(0)], bass: [0], mid: [0], high: [0], beatAge: [99], barAge: [99], barIdx: [1]};
const defaults: RetroProps = {features: empty, states: [{f0: 0, name: 'neutre'}], sizes: {}, spriteDir: 'sprites', ground: 395, mascotH: 380, glyphMinY: 290};

// durée = celle du morceau analysé (props.features.frames) ; taille = props.w/h × 4 (Short 1080×1920, Long 1920×1080) : fournies par pipeline/retro.py
export const Root: React.FC = () => (
  <Composition id="Retro" component={Retro} width={1080} height={1920} fps={30} durationInFrames={1} defaultProps={defaults}
    calculateMetadata={({props}) => ({durationInFrames: Math.max(1, props.features.frames), width: (props.w ?? 270) * 4, height: (props.h ?? 480) * 4})} />
);
