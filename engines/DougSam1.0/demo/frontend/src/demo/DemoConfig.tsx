import {Effects} from '@/common/components/video/effects/Effects';

type EffectLayers = {
  background: keyof Effects;
  highlight: keyof Effects;
};

export const DEMO_SHORT_NAME = 'DougSam 1.0 Demo';
export const RESEARCH_BY_META_AI = 'By Zim Studio';
export const DEMO_FRIENDLY_NAME = 'DougSam 2 Demo';
export const VIDEO_WATERMARK_TEXT = `Modified with ${DEMO_FRIENDLY_NAME}`;
export const PROJECT_GITHUB_URL =
  'https://github.com/dougsam10/dougsam10';
export const AIDEMOS_URL = 'https://aidemos.dougsam10.dev';
export const ABOUT_URL = 'https://dougsam10.dev/dougsam10';
export const EMAIL_ADDRESS = 'dougsam-core@dougsam10.dev';
export const BLOG_URL = 'http://dougsam10.dev/blog/dougsam10';

export const VIDEO_API_ENDPOINT = 'http://localhost:7263';
export const INFERENCE_API_ENDPOINT = 'http://localhost:7263';

export const demoObjectLimit = 3;

export const DEFAULT_EFFECT_LAYERS: EffectLayers = {
  background: 'Original',
  highlight: 'Overlay',
};

export const MAX_UPLOAD_FILE_SIZE = '70MB';
