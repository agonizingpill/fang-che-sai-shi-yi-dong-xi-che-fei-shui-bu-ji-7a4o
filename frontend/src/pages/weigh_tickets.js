        import {workspace} from '../workspace.js';
        import {el} from '../dom.js';

        const page = {
  "title": "雨损秤单工位归属",
  "module": "秤单补录与工位配单",
  "caption": "秤单补录与工位配单",
  "detail": "工位号被雨水泡花后，按各工位稳健距离除以留出阈值配单；并列配法只入账归属一致的秤单。",
  "path": "/weigh_tickets",
  "columns": [
    {
      "name": "code",
      "label": "秤单号"
    },
    {
      "name": "batch",
      "label": "批次"
    },
    {
      "name": "expected_l",
      "label": "水表出水 L"
    },
    {
      "name": "actual_l",
      "label": "桶中回收 L"
    },
    {
      "name": "cloud_ntu",
      "label": "浊度 NTU"
    },
    {
      "name": "state",
      "label": "状态"
    },
    {
      "name": "bay",
      "label": "工位归属"
    },
    {
      "name": "distance",
      "label": "平方稳健距离"
    },
    {
      "name": "cutoff",
      "label": "留出阈值"
    },
    {
      "name": "score",
      "label": "距离/阈值"
    },
    {
      "name": "source",
      "label": "入账方式"
    },
    {
      "name": "reviewer",
      "label": "认领复核员"
    }
  ],
  "layout": "stack",
  "view": "table",
  "actions": [
    {
      "name": "intake_ticket",
      "label": "补录秤单读数",
      "path": "/weigh_tickets/intake",
      "fields": [
        {
          "name": "code",
          "label": "秤单号",
          "kind": "text",
          "initial": "WT-X"
        },
        {
          "name": "batch",
          "label": "批次",
          "kind": "text",
          "initial": "WB-1"
        },
        {
          "name": "expected_l",
          "label": "水表出水 L",
          "kind": "float",
          "initial": 41.2
        },
        {
          "name": "actual_l",
          "label": "桶中回收 L",
          "kind": "float",
          "initial": 39.3
        },
        {
          "name": "cloud_ntu",
          "label": "浊度 NTU",
          "kind": "float",
          "initial": 13
        }
      ],
      "help": "三项读数照抄纸本，重试同一秤单不会重复补录。",
      "roles": [
        "operator",
        "reviewer"
      ],
      "success": "已补录"
    },
    {
      "name": "auto_post",
      "label": "自动入账余单",
      "path": "/weigh_tickets/auto-post",
      "fields": [
        {
          "name": "batch",
          "label": "批次",
          "kind": "text",
          "initial": "WB-1"
        }
      ],
      "help": "只入账所有最优配法里归属相同的秤单，其余保留待认。",
      "roles": [
        "operator",
        "reviewer"
      ],
      "success": "已重配"
    },
    {
      "name": "claim_ticket",
      "label": "复核员认领秤单",
      "path": "/weigh_tickets/claim",
      "fields": [
        {
          "name": "ticket",
          "label": "秤单号",
          "kind": "text",
          "initial": "WT-X"
        },
        {
          "name": "bay",
          "label": "工位号",
          "kind": "text",
          "initial": "BAY-P"
        }
      ],
      "help": "认领后后台会按剩余工位重新配单。",
      "roles": [
        "reviewer"
      ],
      "success": "已认领"
    }
  ]
};

        export const {title} = page;
        export const key = "weigh_tickets";
        export async function render(root, role) {
          await workspace(root, role, page);

        }
