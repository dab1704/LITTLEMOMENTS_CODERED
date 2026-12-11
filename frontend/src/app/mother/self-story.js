// A calm full-screen moment between questions: video, dark green overlay, one line.
import { LinearGradient } from 'expo-linear-gradient';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BackButton, Reveal, screenOptions, useAuthFonts, useReduceMotion } from '../../components/auth';
import { BackgroundVideo } from '../../components/videos';

export default function SelfStory() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const reduce = useReduceMotion();
  const ready = useAuthFonts();
  const { days, language } = useLocalSearchParams();

  if (!ready) return <View style={{ flex: 1, backgroundColor: '#14231F' }} />;

  return (
    <View style={{ flex: 1, backgroundColor: '#14231F' }}>
      <Stack.Screen options={screenOptions(reduce)} />
      <StatusBar style="light" translucent />
      {/* poster at once, the shared video fades in over it; the gradient only shows if both fail */}
      <LinearGradient colors={['#14231F', '#1F3D36']} style={StyleSheet.absoluteFill} />
      <BackgroundVideo which="story" />
      <View style={[StyleSheet.absoluteFill, { backgroundColor: 'rgba(20,35,31,0.72)' }]} pointerEvents="none" />

      <View style={{ paddingTop: insets.top + 4, paddingHorizontal: 22 }}>
        <BackButton light />
      </View>

      <View style={{ flex: 1, justifyContent: 'center', paddingHorizontal: 28 }}>
        <Reveal index={0}>
          <Text accessibilityRole="header" style={{ fontFamily: 'Fraunces_500Medium', fontSize: 40, lineHeight: 46, color: '#fff' }}>
            We will go at your pace.
          </Text>
          <Text style={{ fontFamily: 'DMSans_400Regular', fontSize: 16, lineHeight: 24, color: 'rgba(255,255,255,0.85)', marginTop: 12 }}>
            There are no right or wrong answers.
          </Text>
        </Reveal>
      </View>

      <View style={{ paddingHorizontal: 28, paddingBottom: Math.max(insets.bottom, 12) + 28 }}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Continue"
          onPress={() => router.push({ pathname: '/mother/self-safety', params: { days, language } })}
          style={{ height: 58, borderRadius: 29, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' }}
        >
          <Text style={{ fontFamily: 'DMSans_600SemiBold', fontSize: 17, color: '#14231F' }}>Continue</Text>
        </Pressable>
      </View>
    </View>
  );
}
