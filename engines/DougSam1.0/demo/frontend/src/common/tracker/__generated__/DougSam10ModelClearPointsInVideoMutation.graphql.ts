/**
 * @generated SignedSource<<092c43655450b8af706e546837e0a01c>>
 * @lightSyntaxTransform
 * @nogrep
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest, Mutation } from 'relay-runtime';
export type ClearPointsInVideoInput = {
  sessionId: string;
};
export type DougSam10ModelClearPointsInVideoMutation$variables = {
  input: ClearPointsInVideoInput;
};
export type DougSam10ModelClearPointsInVideoMutation$data = {
  readonly clearPointsInVideo: {
    readonly success: boolean;
  };
};
export type DougSam10ModelClearPointsInVideoMutation = {
  response: DougSam10ModelClearPointsInVideoMutation$data;
  variables: DougSam10ModelClearPointsInVideoMutation$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "input"
  }
],
v1 = [
  {
    "alias": null,
    "args": [
      {
        "kind": "Variable",
        "name": "input",
        "variableName": "input"
      }
    ],
    "concreteType": "ClearPointsInVideo",
    "kind": "LinkedField",
    "name": "clearPointsInVideo",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "success",
        "storageKey": null
      }
    ],
    "storageKey": null
  }
];
return {
  "fragment": {
    "argumentDefinitions": (v0/*: any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "DougSam10ModelClearPointsInVideoMutation",
    "selections": (v1/*: any*/),
    "type": "Mutation",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*: any*/),
    "kind": "Operation",
    "name": "DougSam10ModelClearPointsInVideoMutation",
    "selections": (v1/*: any*/)
  },
  "params": {
    "cacheID": "c23b3d5afca5b235328a562369056527",
    "id": null,
    "metadata": {},
    "name": "DougSam10ModelClearPointsInVideoMutation",
    "operationKind": "mutation",
    "text": "mutation DougSam10ModelClearPointsInVideoMutation(\n  $input: ClearPointsInVideoInput!\n) {\n  clearPointsInVideo(input: $input) {\n    success\n  }\n}\n"
  }
};
})();

(node as any).hash = "020267989385cb8b8f0e5cdde784d17e";

export default node;
