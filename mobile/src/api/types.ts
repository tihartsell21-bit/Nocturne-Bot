export type Me = {
  id: number;
  coins: number;
  age_confirmed: boolean;
  daily_available: boolean;
  ad_rewards_left: number;
  created_at: string;
};

export type Episode = {
  id: number;
  number: number;
  title: string;
  duration_seconds: number;
  thumb_url: string;
  is_free: boolean;
  coin_cost: number;
  unlocked: boolean;
  video_url: string | null;
};

export type Series = {
  id: number;
  slug: string;
  title: string;
  tagline: string;
  synopsis: string;
  cover_url: string;
  character_key: string | null;
  episode_count: number;
};

export type SeriesDetail = Series & { episodes: Episode[] };

export type FeedItem = { episode: Episode; series: Series };

export type Character = {
  key: string;
  name: string;
  title: string;
  accent: string;
  avatar_url: string;
  greeting: string;
  series_slug: string | null;
  free_messages_left: number;
};

export type ChatMessage = {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
};

export type ChatHistory = { character: Character; messages: ChatMessage[] };

export type ChatSendResult = {
  reply: ChatMessage;
  coins: number;
  free_messages_left: number;
  coins_charged: number;
};

export type CoinPack = {
  product_id: string;
  coins: number;
  bonus: number;
  label: string;
  tag?: string | null;
  best: boolean;
};

export type Reward = {
  claimed: boolean;
  coins: number;
  granted: number;
  rewards_left?: number | null;
};
