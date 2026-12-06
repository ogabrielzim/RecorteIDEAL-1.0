import {DougSam10Model} from './DougSam10Model';

export type Headers = {[name: string]: string};

export type TrackerOptions = {
  inferenceEndpoint: string;
};

export type Trackers = {
  'DougSam 1.0': typeof DougSam10Model;
};

export const TRACKER_MAPPING: Trackers = {
  'DougSam 1.0': DougSam10Model,
};
