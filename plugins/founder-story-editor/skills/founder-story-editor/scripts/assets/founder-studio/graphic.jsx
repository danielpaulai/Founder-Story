import React from 'react';
import {AbsoluteFill, Composition, continueRender, delayRender, interpolate, registerRoot, useCurrentFrame} from 'remotion';

const Card = ({text, ink, accent, paper, weight, font}) => {
  const [handle] = React.useState(() => delayRender('Loading the brand font'));
  React.useEffect(() => {
    const load = async () => {
      if (font) {
        const face = new FontFace('FounderKit', 'url(' + font + ')', {weight: '100 900'});
        document.fonts.add(await face.load());
      }
    };
    load().finally(() => continueRender(handle));
  }, [font, handle]);
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 9], [0, 1], {extrapolateRight: 'clamp'});
  const offset = (1 - opacity) * 32;
  return <AbsoluteFill style={{backgroundColor: ink, color: paper, justifyContent: 'center', padding: 98, fontFamily: font ? 'FounderKit, sans-serif' : 'Arial, sans-serif'}}>
    <div style={{opacity, transform: 'translateY(' + offset + 'px)'}}>
      <div style={{width: 126, height: 11, backgroundColor: accent, marginBottom: 42}} />
      <div style={{fontWeight: weight, fontSize: 96, lineHeight: 1.08, overflowWrap: 'anywhere'}}>{text}</div>
    </div>
  </AbsoluteFill>;
};
registerRoot(() => <Composition id="FounderCard" width={1080} height={1920}
  fps={30} durationInFrames={90} component={Card}
  defaultProps={{text: 'Founder story', ink: '#171719', accent: '#e72754', paper: '#ffffff', weight: 700, font: ''}} />);
