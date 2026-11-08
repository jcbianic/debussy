// Généré par `pnpm gen:gateway` depuis gateway.openapi.json (l'OpenAPI de la passerelle) : ne pas modifier à la main.
// Les briques en tirent leurs types (layers/<brique>/app/utils/*.ts : `type X = Schemas["X"]`).
export type paths = {
    "/cards": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Cards */
        get: operations["list_cards_cards_get"];
        put?: never;
        /** Create Card */
        post: operations["create_card_cards_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/cards/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Card */
        get: operations["get_card_cards__id__get"];
        put?: never;
        post?: never;
        /** Delete Card */
        delete: operations["delete_card_cards__id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/cards/{id}/state": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Set Card State */
        post: operations["set_card_state_cards__id__state_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/instance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show */
        get: operations["show_instance_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/instance/restart": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restart */
        post: operations["restart_instance_restart_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/instance/session": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Tell */
        post: operations["tell_instance_session_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/instance/update": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Check */
        get: operations["check_instance_update_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/instance/upkeep": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Upkeep */
        get: operations["upkeep_instance_upkeep_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Sessions */
        get: operations["list_sessions_sessions_get"];
        put?: never;
        /** Create Session */
        post: operations["create_session_sessions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions/{key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Session */
        get: operations["get_session_sessions__key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions/{key}/annotate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Annotate Session */
        post: operations["annotate_session_sessions__key__annotate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions/{key}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Session */
        post: operations["archive_session_sessions__key__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions/{key}/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Tell Session */
        post: operations["tell_session_sessions__key__messages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions/{key}/stop": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Stop Session */
        post: operations["stop_session_sessions__key__stop_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions/{key}/trace": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Trace Of Session */
        get: operations["trace_of_session_sessions__key__trace_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sessions/{key}/tree": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Tree Of Session */
        get: operations["tree_of_session_sessions__key__tree_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
};
export type webhooks = Record<string, never>;
export type components = {
    schemas: {
        /**
         * About
         * @description What runs: Debussy's version, and the instance it runs for (None: Debussy runs bare, as for its own tests).
         */
        About: {
            /** Checkout */
            checkout?: string | null;
            /** Debussy */
            debussy: string;
            instance: components["schemas"]["Instance"] | null;
        };
        /** AccessView */
        AccessView: {
            /** Mode */
            mode: string;
            /** Tools */
            tools: components["schemas"]["ToolCount"][];
        };
        /** Annotate */
        Annotate: {
            /**
             * Title
             * @default
             */
            title?: string;
        };
        /** Archived */
        Archived: {
            /** Archived At */
            archived_at: string;
            /** Name */
            name: string;
            /** Session */
            session: string;
        };
        /** Capacity */
        Capacity: {
            /** Cap */
            cap: number;
            /**
             * Paused
             * @default false
             */
            paused: boolean;
            /** Running */
            running: number;
            /** Waiting */
            waiting: number;
        };
        /**
         * CardDetail
         * @description A card, its journal (oldest first), and the sessions it owns (newest first, archived ones too).
         */
        CardDetail: {
            card: components["schemas"]["CardView"];
            /** Journal */
            journal: components["schemas"]["EntryView"][];
            /** Sessions */
            sessions: components["schemas"]["SessionView"][];
        };
        /** CardListing */
        CardListing: {
            /** Cards */
            cards: components["schemas"]["CardView"][];
            /**
             * Total
             * @default 0
             */
            total: number;
        };
        /** CardView */
        CardView: {
            /**
             * Board
             * @default
             */
            board: string;
            /**
             * Brief
             * @default
             */
            brief: string;
            /** Created At */
            created_at: string;
            /** Id */
            id: number;
            /**
             * Requester
             * @default director
             */
            requester: string;
            /**
             * State
             * @default
             */
            state: string;
            /** Title */
            title: string;
            /** Updated At */
            updated_at: string;
        };
        /** ChangeView */
        ChangeView: {
            /** Added */
            added: number;
            /** Diff */
            diff: string[];
            /**
             * Kind
             * @enum {string}
             */
            kind: "edit" | "write";
            /** Path */
            path: string;
            /** Removed */
            removed: number;
            /** Run */
            run: number;
        };
        /** ConnectorView */
        ConnectorView: {
            /** Calls */
            calls: number;
            /** Name */
            name: string;
            /** Status */
            status: string;
        };
        /** ContextView */
        ContextView: {
            /** Used */
            used: number;
            /** Window */
            window: number;
        };
        /** Say */
        debussy_gateway__instance__Say: {
            /**
             * Text
             * @default
             */
            text?: string;
        };
        /** Say */
        debussy_gateway__session__Say: {
            /** Text */
            text: string;
        };
        /** Deleted */
        Deleted: {
            /** Id */
            id: number;
            /** Title */
            title: string;
        };
        /** Detail */
        Detail: {
            /** Messages */
            messages: components["schemas"]["MessageView"][];
            /** Runs */
            runs: components["schemas"]["RunView"][];
            session: components["schemas"]["SessionView"];
            /**
             * Steps
             * @default []
             */
            steps: components["schemas"]["StepView"][];
        };
        /** @enum {string} */
        Effort: "" | "low" | "medium" | "high" | "xhigh" | "max";
        /** @enum {string} */
        EntryKind: "created" | "state";
        /** EntryView */
        EntryView: {
            /** Actor */
            actor: string;
            /** At */
            at: string;
            /** Id */
            id: number | null;
            kind: components["schemas"]["EntryKind"];
            /**
             * Text
             * @default
             */
            text: string;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** Instance */
        Instance: {
            /**
             * Folder
             * Format: path
             */
            folder: string;
            /** Icon */
            icon?: string | null;
            /** Id */
            id: string;
            /** Name */
            name: string;
            /** Product */
            product?: string | null;
            /** Version */
            version: string;
        };
        /** Listing */
        Listing: {
            capacity: components["schemas"]["Capacity"];
            /** Sessions */
            sessions: components["schemas"]["SessionView"][];
            /**
             * @default {
             *       "statuses": {},
             *       "spent_day": 0,
             *       "spent_week": 0
             *     }
             */
            summary: components["schemas"]["Summary"];
            /**
             * Total
             * @default 0
             */
            total: number;
        };
        /** @enum {string} */
        MessageState: "pending" | "delivered";
        /** MessageView */
        MessageView: {
            /** At */
            at: string;
            /** Body */
            body: string;
            /** Id */
            id: number | null;
            /**
             * Run
             * @default
             */
            run: string;
            /** Sender */
            sender: string;
            /** Sender Name */
            sender_name: string;
            state: components["schemas"]["MessageState"];
        };
        /**
         * NewCard
         * @description What a card is created with. Its board is fixed then; its state may be given (a word), or left for later.
         */
        NewCard: {
            /**
             * Board
             * @default
             */
            board?: string;
            /**
             * Brief
             * @default
             */
            brief?: string;
            /**
             * State
             * @default
             */
            state?: string;
            /** Title */
            title: string;
        };
        /** Restart */
        Restart: {
            /** Asked At */
            asked_at: string;
        };
        /** @enum {string} */
        RunStatus: "starting" | "running" | "done" | "failed" | "stopped" | "lost";
        /** RunView */
        RunView: {
            /** Cost Usd */
            cost_usd: number | null;
            /** Ended At */
            ended_at: string | null;
            /** Id */
            id: string;
            /** N */
            n: number;
            /**
             * Result
             * @default
             */
            result: string;
            /** Started At */
            started_at: string;
            status: components["schemas"]["RunStatus"];
            /**
             * Stop Reason
             * @default
             */
            stop_reason: string;
            /** Turns */
            turns: number | null;
        };
        /** @enum {string} */
        SessionStatus: "held" | "starting" | "running" | "done" | "failed" | "stopped" | "lost";
        /** SessionView */
        SessionView: {
            /**
             * Archived
             * @default false
             */
            archived: boolean;
            /**
             * Archived Reason
             * @default
             */
            archived_reason: string;
            /**
             * Cost Usd
             * @default 0
             */
            cost_usd: number;
            /**
             * Cwd
             * @default
             */
            cwd: string;
            /** @default  */
            effort: components["schemas"]["Effort"];
            /** Ended At */
            ended_at: string | null;
            /** Id */
            id: string;
            /**
             * Model
             * @default
             */
            model: string;
            /** Name */
            name: string;
            /**
             * Owner
             * @default director
             */
            owner: string;
            /**
             * Owner Name
             * @default director
             */
            owner_name: string;
            /**
             * Pending
             * @default 0
             */
            pending: number;
            /**
             * Requester
             * @default director
             */
            requester: string;
            /**
             * Requester Name
             * @default director
             */
            requester_name: string;
            /**
             * Role
             * @default
             */
            role: string;
            /**
             * Runs
             * @default 0
             */
            runs: number;
            /** Started At */
            started_at: string;
            status: components["schemas"]["SessionStatus"];
            /**
             * Sub Sessions
             * @default 0
             */
            sub_sessions: number;
            /**
             * Thread
             * @default
             */
            thread: string;
            /**
             * Title
             * @default
             */
            title: string;
        };
        /** SkillView */
        SkillView: {
            /** Count */
            count: number;
            /** Name */
            name: string;
            /** Runs */
            runs: number[];
        };
        /**
         * Start
         * @description What a session is started with. Given only for a name that does not exist yet (or whose session is archived).
         */
        Start: {
            /**
             * Cwd
             * @default
             */
            cwd?: string;
            /** @default  */
            effort?: components["schemas"]["Effort"];
            /**
             * Model
             * @default
             */
            model?: string;
            /**
             * Owner
             * @default
             */
            owner?: string;
            /**
             * Role
             * @default
             */
            role?: string;
            /**
             * Thread
             * @default
             */
            thread?: string;
            /**
             * Title
             * @default
             */
            title?: string;
        };
        /** StepView */
        StepView: {
            /** Kind */
            kind: string;
            /** Text */
            text: string;
        };
        /** Stopped */
        Stopped: {
            /**
             * Killed
             * @default
             */
            killed: string;
            /** Name */
            name: string;
            /** Session */
            session: string;
        };
        /**
         * Summary
         * @description The state of the sessions, whatever a list narrows: how many not archived are in each status, what the runs of the last day
         *     and of the last week cost.
         */
        Summary: {
            /**
             * Spent Day
             * @default 0
             */
            spent_day: number;
            /**
             * Spent Week
             * @default 0
             */
            spent_week: number;
            /**
             * Statuses
             * @default {}
             */
            statuses: {
                [key: string]: number;
            };
        };
        /** Tell */
        Tell: {
            /**
             * Name
             * @default
             */
            name?: string;
            start?: components["schemas"]["Start"] | null;
            /** Text */
            text: string;
        };
        /** To */
        To: {
            /** To */
            to: string;
        };
        /** Told */
        Told: {
            /**
             * N
             * @default 0
             */
            n: number;
            /** Name */
            name: string;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "started" | "resumed" | "queued" | "held";
            /**
             * Run
             * @default
             */
            run: string;
            /** Session */
            session: string;
            /**
             * Why
             * @default
             */
            why: string;
        };
        /** ToolCount */
        ToolCount: {
            /** Name */
            name: string;
            /** Uses */
            uses: number;
        };
        /** ToolView */
        ToolView: {
            /**
             * Arg
             * @default
             */
            arg: string;
            /** Name */
            name: string;
            /**
             * Ok
             * @default true
             */
            ok: boolean;
            /**
             * Output
             * @default
             */
            output: string;
        };
        /**
         * Trace
         * @description What a session's runs did, read from their streams (`Sessions.trace`): each run's words and tools, and what they add up to:
         *     where it works, the files changed, the skills, the connectors, the permission mode and the tools, how full the context is.
         */
        Trace: {
            access: components["schemas"]["AccessView"] | null;
            /**
             * Changes
             * @default []
             */
            changes: components["schemas"]["ChangeView"][];
            /**
             * Connectors
             * @default []
             */
            connectors: components["schemas"]["ConnectorView"][];
            context: components["schemas"]["ContextView"] | null;
            /** Runs */
            runs: components["schemas"]["TracedRun"][];
            /** Session */
            session: string;
            /**
             * Skills
             * @default []
             */
            skills: components["schemas"]["SkillView"][];
            workspace: components["schemas"]["WorkspaceView"];
        };
        /**
         * TracedRun
         * @description What one run did on the way: what it said, and the tools it called (with what they answered).
         */
        TracedRun: {
            /** Id */
            id: string;
            /** N */
            n: number;
            /** Says */
            says: string[];
            /** Tools */
            tools: components["schemas"]["ToolView"][];
        };
        /**
         * Tree
         * @description The tree of a session, from its root, depth first; `focus` is the session asked for; `partial` when the bound cut it; `links`
         *     in the tree's order, one per sub-session whose owner is in the tree.
         */
        Tree: {
            /** Focus */
            focus: string;
            /** Links */
            links: components["schemas"]["TreeLink"][];
            /** Messages */
            messages: components["schemas"]["TreeMessage"][];
            /**
             * Partial
             * @default false
             */
            partial: boolean;
            /** Root */
            root: string;
            /** Sessions */
            sessions: components["schemas"]["TreeNode"][];
        };
        /**
         * TreeLink
         * @description What a sub-session (`session`) and its owner (`owner`) said to each other, in order: the messages both ways and the results of
         *     the sub-session's runs. `down` counts the messages from the owner, `up` those to it, `results` the runs that ended with a result.
         */
        TreeLink: {
            /** Down */
            down: number;
            /** Owner */
            owner: string;
            /** Results */
            results: number;
            /** Session */
            session: string;
            /** Steps */
            steps: components["schemas"]["TreeLinkStep"][];
            /** Up */
            up: number;
        };
        /**
         * TreeLinkStep
         * @description One step of a link: a message (`message`, its id in `Tree.messages`) or the result of a run of the sub-session (`run`, its n).
         */
        TreeLinkStep: {
            /** At */
            at: string;
            /** Message */
            message: number | null;
            /** Run */
            run: number | null;
        };
        /**
         * TreeMessage
         * @description Something told to a session of the tree, word for word. `sender` is its sender's key (a session's id, `director`, an engine
         *     entry); `sender_run` the run of that session live when it was said (deduced, not stored); `run` the run that read it (None while
         *     pending); `link` the index in `Tree.links` of the link it belongs to (None: said outside any link).
         */
        TreeMessage: {
            /** At */
            at: string;
            /** Body */
            body: string;
            /** Delivered At */
            delivered_at: string | null;
            /** Id */
            id: number;
            /** Link */
            link: number | null;
            /** Run */
            run: number | null;
            /** Sender */
            sender: string;
            /** Sender Name */
            sender_name: string;
            /** Sender Run */
            sender_run: number | null;
            /** Session */
            session: string;
            state: components["schemas"]["MessageState"];
        };
        /**
         * TreeNode
         * @description A session of the tree. `owner` is its owner's key (the owner session's id, `director`…), `owner_name` what to show; `link` the
         *     index in `Tree.links` of the link to its owner, when its owner is in the tree.
         */
        TreeNode: {
            /**
             * Archived
             * @default false
             */
            archived: boolean;
            /**
             * Cost Usd
             * @default 0
             */
            cost_usd: number;
            /** Depth */
            depth: number;
            /** Ended At */
            ended_at: string | null;
            /** Id */
            id: string;
            /** Link */
            link: number | null;
            /** Name */
            name: string;
            /** Owner */
            owner: string;
            /** Owner Name */
            owner_name: string;
            /**
             * Role
             * @default
             */
            role: string;
            /**
             * Runs
             * @default []
             */
            runs: components["schemas"]["TreeRun"][];
            /** Started At */
            started_at: string;
            status: components["schemas"]["SessionStatus"];
            /**
             * Title
             * @default
             */
            title: string;
        };
        /** TreeRun */
        TreeRun: {
            /** Cost Usd */
            cost_usd: number | null;
            /** Ended At */
            ended_at: string | null;
            /** N */
            n: number;
            /**
             * Result
             * @default
             */
            result: string;
            /** Started At */
            started_at: string;
            status: components["schemas"]["RunStatus"];
        };
        /** UpdateCheck */
        UpdateCheck: {
            /** Behind */
            behind: string[];
            /** Checked At */
            checked_at: string;
            /** Latest */
            latest: string | null;
            /** Running */
            running: string;
            /** Source */
            source: string;
            /** Up To Date */
            readonly up_to_date: boolean;
        };
        /** UpkeepState */
        UpkeepState: {
            /**
             * Changed
             * @default false
             */
            changed?: boolean;
            defined?: components["schemas"]["Instance"] | null;
            /**
             * Problem
             * @default
             */
            problem?: string;
            /**
             * Restarting
             * @default false
             */
            restarting?: boolean;
            session?: components["schemas"]["SessionView"] | null;
        };
        /** ValidationError */
        ValidationError: {
            /** Context */
            ctx?: Record<string, never>;
            /** Input */
            input?: unknown;
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /** Why */
        Why: {
            /**
             * Reason
             * @default
             */
            reason?: string;
        };
        /** WorkspaceView */
        WorkspaceView: {
            /**
             * Branch
             * @default
             */
            branch: string;
            /**
             * Cwd
             * @default
             */
            cwd: string;
            /**
             * Linked
             * @default false
             */
            linked: boolean;
            /**
             * Repo
             * @default
             */
            repo: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
};
export type $defs = Record<string, never>;
export interface operations {
    list_cards_cards_get: {
        parameters: {
            query?: {
                board?: string;
                limit?: number;
                offset?: number;
                q?: string;
                state?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardListing"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_card_cards_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewCard"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_card_cards__id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_card_cards__id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Deleted"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_card_state_cards__id__state_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["To"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CardView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: boolean;
                    };
                };
            };
        };
    };
    show_instance_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["About"];
                };
            };
        };
    };
    restart_instance_restart_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Restart"];
                };
            };
        };
    };
    tell_instance_session_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["debussy_gateway__instance__Say"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Told"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    check_instance_update_get: {
        parameters: {
            query?: {
                fresh?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UpdateCheck"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    upkeep_instance_upkeep_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UpkeepState"];
                };
            };
        };
    };
    list_sessions_sessions_get: {
        parameters: {
            query?: {
                all?: boolean;
                asc?: boolean;
                limit?: number;
                offset?: number;
                owner?: string;
                q?: string;
                role?: string;
                roots?: boolean;
                sort?: string;
                status?: string;
                thread?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Listing"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_session_sessions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Tell"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Told"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_session_sessions__key__get: {
        parameters: {
            query?: {
                steps?: number;
            };
            header?: never;
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Detail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    annotate_session_sessions__key__annotate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Annotate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_session_sessions__key__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["Why"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Archived"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    tell_session_sessions__key__messages_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["debussy_gateway__session__Say"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Told"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stop_session_sessions__key__stop_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["Why"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Stopped"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    trace_of_session_sessions__key__trace_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Trace"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    tree_of_session_sessions__key__tree_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Tree"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}

export type Schemas = components["schemas"];
