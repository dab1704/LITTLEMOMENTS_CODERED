// The two background videos, made ONCE at app start (in the root layout) and shared with the screens.
// They start buffering while the splash screen is still showing, so a screen never waits for them.
import { Asset } from 'expo-asset';
import { useFocusEffect } from 'expo-router';
import { useVideoPlayer, VideoView } from 'expo-video';
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Animated, AppState, Image, Platform, StyleSheet } from 'react-native';

// the files, in one place (intro_light.mp4 is a smaller copy of the intro, if you want a faster start)
export const FILES = {
  intro: { video: require('../../assets/intro.mp4'), poster: require('../../assets/intro_poster.jpg') },
  story: { video: require('../../assets/story.mp4'), poster: require('../../assets/story_poster.jpg') },
};

// Download or unpack the posters and videos now, so they are ready when a screen needs them.
export const preloadAssets = () =>
  Asset.loadAsync(Object.values(FILES).flatMap((f) => [f.poster, f.video]));

const VideoContext = createContext(null);

// muted, looped, NOT playing: it only buffers until its screen is shown
const setup = (p) => {
  p.loop = true;
  p.muted = true;
};

export function VideoProvider({ children }) {
  const intro = useVideoPlayer(FILES.intro.video, setup);
  const story = useVideoPlayer(FILES.story.video, setup);
  const value = useRef({ intro, story }).current;
  return <VideoContext.Provider value={value}>{children}</VideoContext.Provider>;
}

export const useVideos = () => useContext(VideoContext);

// true once a player has loaded its file (or failed: then we stop waiting for it)
export function usePlayerReady(player) {
  const [ready, setReady] = useState(player.status === 'readyToPlay' || player.status === 'error');
  useEffect(() => {
    const sub = player.addListener('statusChange', ({ status }) => {
      if (status === 'readyToPlay' || status === 'error') setReady(true);
    });
    return () => sub.remove();
  }, [player]);
  return ready;
}

// Full-screen background: the poster shows at once, the video fades in over it (400 ms)
// after its first frame. If the video fails, the poster simply stays. Put it first on a screen.
export function BackgroundVideo({ which }) {
  const player = useVideos()[which];
  const { poster } = FILES[which];
  const fade = useRef(new Animated.Value(0)).current;
  const onScreen = useRef(false);
  const shown = useRef(false);
  const [failed, setFailed] = useState(false);

  const showVideo = useCallback(() => {
    if (shown.current) return;
    shown.current = true;
    Animated.timing(fade, { toValue: 1, duration: 400, useNativeDriver: true }).start();
  }, [fade]);

  // play while this screen is in front, pause when leaving (the other screen needs the video session)
  useFocusEffect(
    useCallback(() => {
      onScreen.current = true;
      player.play();
      return () => {
        onScreen.current = false;
        player.pause();
      };
    }, [player]),
  );

  useEffect(() => {
    // There are no controls, so any stop is not from the user: start again at once.
    const keepPlaying = () => {
      if (!onScreen.current) return;
      try {
        player.play();
      } catch (e) {
        // player was released; nothing to do
      }
    };
    const subs = [
      player.addListener('statusChange', ({ status }) => {
        if (status === 'error') setFailed(true);
        else if (status === 'idle') keepPlaying();
      }),
      player.addListener('playingChange', ({ isPlaying }) => {
        if (!isPlaying) keepPlaying();
        // backup in case the first-frame signal does not come again when the screen is shown a second time
        else setTimeout(showVideo, 500);
      }),
      player.addListener('playToEnd', keepPlaying),
      AppState.addEventListener('change', (state) => {
        if (state === 'active') keepPlaying();
      }),
    ];
    return () => subs.forEach((sub) => sub.remove());
  }, [player, showVideo]);

  return (
    <>
      <Image
        source={poster}
        resizeMode="cover"
        style={StyleSheet.absoluteFill}
        accessible={false}
        importantForAccessibility="no"
      />
      {!failed && (
        <Animated.View style={[StyleSheet.absoluteFill, { opacity: fade }]} pointerEvents="none">
          <VideoView
            player={player}
            style={StyleSheet.absoluteFill}
            contentFit="cover"
            nativeControls={false}
            allowsPictureInPicture={false}
            surfaceType={Platform.OS === 'android' ? 'textureView' : undefined}
            onFirstFrameRender={showVideo}
            accessible={false}
            importantForAccessibility="no-hide-descendants"
            accessibilityElementsHidden
          />
        </Animated.View>
      )}
    </>
  );
}
