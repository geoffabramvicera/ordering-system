import unittest

from main import process_orders, select_next_customer


def make_order(order_id, priority, arrival_time, burst_time, lane="Regular"):
    return {
        "order_id": order_id,
        "lane": lane,
        "priority": priority,
        "items": [],
        "total_price": 0,
        "arrival_time": arrival_time,
        "burst_time": burst_time,
        "status": "Pending",
    }


def metrics(order):
    return {
        "start_time": order["start_time"],
        "completion_time": order["completion_time"],
        "turnaround_time": order["turnaround_time"],
        "waiting_time": order["waiting_time"],
    }


def order_ids(orders):
    return [order["order_id"] for order in orders]


class SelectNextCustomerTests(unittest.TestCase):
    def test_single_candidate_is_returned(self):
        order = make_order(1, 2, 0, 5)
        self.assertIs(select_next_customer([order]), order)

    def test_priority_lane_wins_over_earlier_regular(self):
        regular = make_order(1, 2, 0, 5)
        priority = make_order(2, 1, 9, 3)
        self.assertIs(select_next_customer([regular, priority]), priority)

    def test_arrival_time_breaks_priority_tie(self):
        later = make_order(1, 2, 3, 5)
        earlier = make_order(2, 2, 0, 5)
        self.assertIs(select_next_customer([later, earlier]), earlier)

    def test_order_id_breaks_arrival_tie(self):
        higher_id = make_order(7, 2, 0, 5)
        lower_id = make_order(3, 2, 0, 5)
        self.assertIs(select_next_customer([higher_id, lower_id]), lower_id)

    def test_selection_does_not_depend_on_input_order(self):
        orders = [
            make_order(4, 2, 2, 1),
            make_order(2, 1, 5, 1),
            make_order(3, 2, 0, 1),
        ]
        expected = 2
        self.assertEqual(select_next_customer(orders)["order_id"], expected)
        self.assertEqual(
            select_next_customer(list(reversed(orders)))["order_id"], expected
        )


class ProcessOrdersTests(unittest.TestCase):
    def test_processing_order_and_metrics(self):
        orders = [
            make_order(1, 2, 0, 5),
            make_order(2, 1, 0, 3),
            make_order(3, 2, 0, 2),
        ]
        results = process_orders(orders)
        self.assertEqual(order_ids(results), [2, 1, 3])
        self.assertEqual(
            metrics(results[0]),
            {"start_time": 0, "completion_time": 3, "turnaround_time": 3, "waiting_time": 0},
        )
        self.assertEqual(
            metrics(results[1]),
            {"start_time": 3, "completion_time": 8, "turnaround_time": 8, "waiting_time": 3},
        )
        self.assertEqual(
            metrics(results[2]),
            {"start_time": 8, "completion_time": 10, "turnaround_time": 10, "waiting_time": 8},
        )

    def test_priority_order_does_not_preempt_running_order(self):
        orders = [
            make_order(1, 2, 0, 10),
            make_order(2, 1, 1, 3),
        ]
        results = process_orders(orders)
        self.assertEqual(order_ids(results), [1, 2])
        self.assertEqual(
            metrics(results[0]),
            {"start_time": 0, "completion_time": 10, "turnaround_time": 10, "waiting_time": 0},
        )
        self.assertEqual(
            metrics(results[1]),
            {"start_time": 10, "completion_time": 13, "turnaround_time": 12, "waiting_time": 9},
        )

    def test_idle_gap_jumps_to_next_arrival(self):
        orders = [
            make_order(1, 2, 0, 2),
            make_order(2, 2, 10, 1),
        ]
        results = process_orders(orders)
        self.assertEqual(order_ids(results), [1, 2])
        self.assertEqual(metrics(results[1])["start_time"], 10)
        self.assertEqual(
            metrics(results[1]),
            {"start_time": 10, "completion_time": 11, "turnaround_time": 1, "waiting_time": 0},
        )

    def test_arrival_time_tie_break(self):
        orders = [
            make_order(5, 2, 2, 2),
            make_order(1, 2, 0, 2),
        ]
        results = process_orders(orders)
        self.assertEqual(order_ids(results), [1, 5])
        self.assertEqual(metrics(results[1])["waiting_time"], 0)

    def test_order_id_tie_break(self):
        orders = [
            make_order(9, 2, 0, 1),
            make_order(4, 2, 0, 1),
        ]
        results = process_orders(orders)
        self.assertEqual(order_ids(results), [4, 9])

    def test_single_order_metrics(self):
        results = process_orders([make_order(1, 2, 5, 3)])
        self.assertEqual(
            metrics(results[0]),
            {"start_time": 5, "completion_time": 8, "turnaround_time": 3, "waiting_time": 0},
        )

    def test_empty_queue_raises_value_error(self):
        # The API returns 400 for an empty queue before calling process_orders,
        # but the function itself cannot handle an empty list because it calls
        # min() on an empty sequence.
        with self.assertRaises(ValueError):
            process_orders([])


if __name__ == "__main__":
    unittest.main()
