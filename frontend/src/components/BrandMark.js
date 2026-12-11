import Svg, { Path } from 'react-native-svg';
import { useAppearance } from '../appearance';

export function BrandMark({ size = 32, lightInk = false }) {
  const { mode } = useAppearance();
  const dark = lightInk || mode === 'dark';
  return <Svg width={size} height={size * 1.17} viewBox="0 0 190 223" accessible={false}>
    <Path fill={dark ? '#F5CCE5' : '#56304A'} d="M45 43C51 16 74 3 95 5c18 2 26 18 23 36-2 14-12 21-13 35l1 3c-9 2-13 8-17 13-4 4-12 3-22 1-4 12-15 21-18 40-4 26 11 48 34 47 19 0 40-16 55-37 2-3 6-5 10-5 9 0 18-1 25 1 8 3 9 8 7 15-12 34-48 60-87 62-48 3-82-29-85-68-2-28 15-52 42-71-9 4-22 5-28-4C14 61 21 47 45 43Z" />
    <Path fill={dark ? '#C69BE5' : '#9B5F98'} d="M69 126c9-10 18-12 24-18 2-16 17-26 31-23 13 2 20 15 19 29-2 23-24 46-54 57-16 6-29 2-30-10-2-12 2-25 10-35Z" />
  </Svg>;
}
