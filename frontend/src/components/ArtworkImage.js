import { useSyncExternalStore } from 'react';
import { Image as CachedImage } from 'expo-image';

// App-lifetime references retain the decoded native images across route unmounts.
// Bound decode dimensions rather than retaining full-resolution source bitmaps.
const images = new Map();
const pending = new Map();
const listeners = new Set();
const subscribe = listener => { listeners.add(listener); return () => listeners.delete(listener); };

export function loadArtwork(source, maxWidth = 800) {
  if (images.has(source)) return Promise.resolve(images.get(source));
  if (pending.has(source)) return pending.get(source);
  const task = CachedImage.loadAsync(source, { maxWidth }).then(image => {
    images.set(source, image);
    listeners.forEach(listener => listener());
    return image;
  }).finally(() => pending.delete(source));
  pending.set(source, task);
  return task;
}

export const CORE_ARTWORK = [
  [require('../../assets/moments/plum-journal.png'), 640],
  [require('../../assets/moments/home-light-background.png'), 1200],
  [require('../../assets/moments/maya-seated-rest.png'), 800],
  [require('../../assets/moments/maya-seated-speaking.png'), 800],
  [require('../../assets/moments/journal-plum-poster.png'), 1000],
  [require('../../assets/moments/journal-plum-last.png'), 1000],
];
export const preloadArtwork = () => Promise.all(CORE_ARTWORK.map(([source, width]) => loadArtwork(source, width)));

export function ArtworkImage({ source, resizeMode = 'cover', ...props }) {
  const image = useSyncExternalStore(subscribe, () => images.get(source), () => undefined);
  return <CachedImage {...props} source={image ?? source} contentFit={resizeMode === 'stretch' ? 'fill' : resizeMode}
    cachePolicy="memory-disk" priority="high" transition={0} />;
}
