// Browser version of videos.js: a plain themed background instead of the licensed videos.
// Nothing here may require() the video or poster files, so they can never be put in the web build.
import { LinearGradient } from 'expo-linear-gradient';
import { StyleSheet } from 'react-native';

import { theme } from '../theme';

export const preloadAssets = async () => {};
export const VideoProvider = ({ children }) => children;
export const useVideos = () => ({});
export const usePlayerReady = () => true;

export function BackgroundVideo() {
  return <LinearGradient colors={[theme.ink, theme.primary]} style={StyleSheet.absoluteFill} pointerEvents="none" />;
}
