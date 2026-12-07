import React from 'react';
import {CalculateMetadataFunction, Composition, staticFile} from 'remotion';
import {getAudioDurationInSeconds} from '@remotion/media-utils';
import {Cartoon} from './Cartoon';
import {Explication} from './Explication';
import {Histoire} from './Histoire';
import {Ville} from './ville/Ville';
import {Avatar, Banner} from './ville/Brand';
import {Thumb} from './ville/Thumb';
import {FPS, H, W} from './common/layout';
import type {VideoProps} from './types';
import sample from './sample-props.json';

/** Durée de la vidéo = durée réelle du fichier audio (props.duration en secours). */
const calculateMetadata: CalculateMetadataFunction<VideoProps> = async ({props}) => {
  let seconds = props.duration;
  if (props.audio) {
    try {
      seconds = await getAudioDurationInSeconds(staticFile(props.audio));
    } catch (e) {
      console.warn(`Durée audio illisible (${props.audio}), utilisation de props.duration`, e);
    }
  }
  return {durationInFrames: Math.max(FPS, Math.ceil(seconds * FPS))};
};

const defaults = sample as unknown as VideoProps;

export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="Explication"
      component={Explication}
      width={W}
      height={H}
      fps={FPS}
      durationInFrames={FPS * 30}
      defaultProps={{...defaults, script: {...defaults.script, type: 'explication' as const}}}
      calculateMetadata={calculateMetadata}
    />
    <Composition
      id="Histoire"
      component={Histoire}
      width={W}
      height={H}
      fps={FPS}
      durationInFrames={FPS * 30}
      defaultProps={{...defaults, script: {...defaults.script, type: 'histoire' as const}}}
      calculateMetadata={calculateMetadata}
    />
    <Composition
      id="Cartoon"
      component={Cartoon}
      width={W}
      height={H}
      fps={FPS}
      durationInFrames={FPS * 30}
      defaultProps={defaults}
      calculateMetadata={calculateMetadata}
    />
    <Composition
      id="Ville"
      component={Ville}
      width={W}
      height={H}
      fps={FPS}
      durationInFrames={FPS * 30}
      defaultProps={defaults}
      calculateMetadata={calculateMetadata}
    />
    <Composition id="Thumb" component={Thumb} width={W} height={H} fps={FPS} durationInFrames={1} defaultProps={defaults} />
    <Composition id="Avatar" component={Avatar} width={800} height={800} fps={30} durationInFrames={1} />
    <Composition id="Banner" component={Banner} width={2560} height={1440} fps={30} durationInFrames={1} />
  </>
);
