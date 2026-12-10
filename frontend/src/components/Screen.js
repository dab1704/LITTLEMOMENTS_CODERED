import { Link } from 'expo-router';
import { Text, View } from 'react-native';

// Shared placeholder layout: a title, a TODO line and some content.
export function Screen({ title, todo, children }) {
  return (
    <View className="flex-1 items-center justify-center gap-4 bg-white p-6">
      <Text className="text-2xl font-bold text-slate-900">{title}</Text>
      {todo ? <Text className="text-center text-base text-slate-500">{todo}</Text> : null}
      {children}
    </View>
  );
}

export function NavButton({ href, label }) {
  return (
    <Link href={href} className="w-full overflow-hidden rounded-xl bg-slate-800 p-4 text-center text-lg text-white">
      {label}
    </Link>
  );
}
