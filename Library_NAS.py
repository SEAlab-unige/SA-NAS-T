import random
import copy
import numpy as np
import torch

import Library_Block
import Library_Net

import Library_data_loading

import Library_compute_stats

import Library_energy_estimator

# Class defining all the evolutionary instance of the Neural Architecture Search with
# energy constraints and sampling optimization (SA-NAS_T)
class NAS:
    def __init__(self,
                 check_hw=False, life_hours_thr=np.inf,
                 n_generations=1000, n_child=5, n_mutations=2,
                 smart_start=True, is_random_walk=False,
                 nas_saver_name="NAS_logger",
                 n_epochs=3, batch_size=32, multistart=3,
                 seed=42, sensor_index=1, dataset="Z24",
                 coeff=50,
                 time_l=50, time_h=655,
                 freq_l=20, freq_h=50,
                 num_output=2, max_attempts=100):

        # Search parameters
        self.n_generations = n_generations
        self.n_child = n_child
        self.n_mutations = n_mutations
        self.smart_start = smart_start
        self.is_random_walk = is_random_walk
        self.seed = seed
        self.max_attempts = max_attempts
        np.random.seed(seed)

        # Energy constraint setup
        self.check_hw = check_hw
        self.life_hours_thr = life_hours_thr

        # Training setup of candidate networks
        self.n_epochs = n_epochs
        self.batch_size = batch_size
        self.multistart = multistart

        # Dataset setup
        self.dataset = dataset
        self.data_path = "./Datasets/"+self.dataset+"/Data/"
        self.num_output = num_output

        # Sampling setup
        self.sensor_index = sensor_index
        self.coeff = coeff
        self.time_l = time_l
        self.time_h = time_h
        self.freq_l = freq_l
        self.freq_h = freq_h

        self.nas_saver_name = nas_saver_name
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write('-------------------------NEW NAS--------------------' + '\n')

    # Main function performing a full architecture search procedure implementing the evolutionary search procedure.
    def run_NAS(self):
        absolute_best_score = -10000000

        # First parent architecture. Selected based on prior research work on the topic.
        if self.check_hw:
            parent = self.generate_smart_parent_wit_lifetime()
        else:
            parent = self.generate_smart_parent()
        best_network = copy.copy(parent)

        # Loop over generations
        for i_gen in range(self.n_generations):
            with open(self.nas_saver_name + '.txt', 'a') as writer:
                writer.write('----------------------------------- \n GENERATION ' + str(i_gen) + ' \n')

            # For each generation a pool of children is generated and the best one is selected
            parent, gen_best_score = self.one_nas_step(parent)

            # Generalization performance are saved in the case a new absolute best on the validation set is found
            best_network, absolute_best_score = self.best_update(gen_best_score, absolute_best_score, parent, best_network, i_gen)
        return parent, best_network

    # This function saves and stores the best network found and the corresponding statistics
    def best_update(self, gen_best_score, absolute_best_score, parent, best_network, i_gen):
        if gen_best_score > absolute_best_score:
            absolute_best_score = gen_best_score
            best_network = copy.copy(parent)
            with open(self.nas_saver_name + '.txt', 'a') as writer:
                writer.write('----------------------------------- \n NEW ABSOLUTE BEST FOUND AT GENERATION ' + str(i_gen) + ' \n')
            self.save_partial(best_network, i_gen)
            best_network.dump()
        return best_network, absolute_best_score

    # A function that generates a predefined parent network used at the beginning of the search procedure
    def generate_smart_parent(self):
        time = np.random.randint(low=self.time_l, high=self.time_h)
        freq = np.random.randint(low=self.freq_l, high=self.freq_h)

        n_filters_dim0 = 5
        n_filters_dim1 = 3

        b0 = Library_Block.Block(input_channels=1, n_filters=n_filters_dim0, kernel_size=(self.coeff, 3),
                                 is_pool=True, pool_size=(1, 2), pool_stride=(1, 2),
                                 is_dropout=False, stride=1, nas_saver_name=self.nas_saver_name)
        b1 = Library_Block.Block(input_channels=5, n_filters=n_filters_dim1, kernel_size=(1, 3),
                                 is_pool=False, pool_size=(1, 2), pool_stride=(1, 2),
                                 is_dropout=False, stride=1, nas_saver_name=self.nas_saver_name)
        parent = Library_Net.Net(block_list=[b0, b1], coeff=self.coeff, time=time, freq=freq,
                                 n_epochs=self.n_epochs, multistart=self.multistart,
                                 nas_saver_name=self.nas_saver_name, num_output=self.num_output)
        parent.inst_torch()

        return parent

    # This function regenerate instance of the first parent network changing sampling parameters until the energy constraint is meet
    def generate_smart_parent_wit_lifetime(self):
        for i_try in range(self.max_attempts):
            parent = self.generate_smart_parent()
            parent.inst_torch()
            one_datum = Library_data_loading.DiskDatasetOneDatum(self.data_path, self.sensor_index,
                                                                 parent.coeff, parent.time,
                                                                 parent.freq, dataset_name=self.dataset)
            dummy_loader = Library_data_loading.DataLoader(one_datum, batch_size=1, shuffle=True)
            dummy_input = next(iter(dummy_loader))[0].to(parent.device)
            parent.compute_flops(dummy_input)

            time = parent.time / 1000 if self.dataset == "CWRU" else parent.time
            detections_per_hour = 6 if self.dataset == "CWRU" else 1
            tmp, life_hours = Library_energy_estimator.Energy_Simulator(parent.coeff, time, parent.freq, parent.flops,
                                                                        protocol='802.15.4', architecture="fully", model_output=1, verbose=0,
                                                                        detections_per_hour=detections_per_hour)
            if life_hours > self.life_hours_thr:
                return parent
        raise ValueError("No feasible initial parent found within the maximum number of attempts")

    # This function generates children networks and select the best one after performing a proxy training procedure
    def one_nas_step(self, parent):
        child_set = self.new_generation(parent)
        gen_per = self.proxy_train_generation(child_set)
        best_child, best_score = self.best_child_selection(child_set, gen_per)

        return best_child, best_score

    # Function generating a children set by applying random mutations to a parent architecture
    def new_generation(self, parent):
        child_set = []
        # When is_random_walk is False the parent architecture is included among the candidates without modification
        if not self.is_random_walk:
            child_set.append(copy.copy(parent))
            with open(self.nas_saver_name + '.txt', 'a') as writer:
                writer.write(" Parent; ")
            parent.dump()

        # The children are generated by applying random mutation to the parent architecture.

        for i_child in range(self.n_child):
            with open(self.nas_saver_name + '.txt', 'a') as writer:
                writer.write(" CHILD i-th = " + str(i_child) + "; \n")
            child = self.mutate_network_and_control(parent)
            # The number of mutations is controlled by n_mutations parameters
            if self.n_mutations > 1:
                for i_mut in range(self.n_mutations):
                    child = self.mutate_network_and_control(child)
            child_set.append(child)
            child.dump()
        return child_set

    # When a new architecture is generated the software checks if the graph is still valid and correct
    # errors that prevent the generation of the Torch instance.
    def mutate_network_and_control(self, parent):
        # If the energy check is valid the network is also tested for energy compliance with the preset threshold
        if not self.check_hw:
            child_net = self.mutate_network(parent)
        else:
            child_net = self.mutate_network_with_lifetime(parent)
        return child_net

    # The parent graph is mutated using three possible operations
    def mutate_network(self, parent):
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write('\n MUTATION ')

        parent_blocks = copy.deepcopy(parent.block_list)

        # In this instance, the sampling parameters are always changed when a network is mutated
        # ensuring a broad exploration of such parameters
        time = np.random.randint(low=self.time_l, high=self.time_h)
        freq = np.random.randint(low=self.freq_l, high=self.freq_h)

        act = random.randint(0, 2)  # 0 remove, 1 change, 2 add
        if act == 0:
            self.remove_block(parent_blocks)
        if act == 1:
            self.add_block(parent_blocks)
        if act == 2:
            self.change_block(parent_blocks)

        # The list of blocks is tested to ensure the blocks configuration leads to an admissible network
        self.correct_blocklist(parent_blocks, self.coeff, time, freq)

        child_block = parent_blocks
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write(" net_depth = " + str(len(child_block)) + "; ")

        child_net = Library_Net.Net(child_block, nas_saver_name=self.nas_saver_name,
                                    n_epochs=self.n_epochs, multistart=self.multistart,
                                    coeff=self.coeff, time=time, freq=freq, num_output=self.num_output)

        return child_net

    # Extended version of mutate_network where the energy constraint is controlled
    def mutate_network_with_lifetime(self, parent):
        for i_try in range(self.max_attempts):
            child_net = self.mutate_network(parent)
            child_net.inst_torch()
            one_datum = Library_data_loading.DiskDatasetOneDatum(self.data_path, self.sensor_index,
                                                                 child_net.coeff, child_net.time, child_net.freq,
                                                                 dataset_name=self.dataset)
            dummy_loader = Library_data_loading.DataLoader(one_datum, batch_size=1, shuffle=True)
            dummy_input = next(iter(dummy_loader))[0].to(child_net.device)
            child_net.compute_flops(dummy_input)

            time = child_net.time / 1000 if self.dataset == "CWRU" else child_net.time
            detections_per_hour = 6 if self.dataset == "CWRU" else 1
            tmp, life_hours = Library_energy_estimator.Energy_Simulator(child_net.coeff, time, child_net.freq, child_net.flops,
                                                                        protocol='802.15.4', architecture="fully",
                                                                        model_output=1, verbose=0, detections_per_hour=detections_per_hour)
            if life_hours > self.life_hours_thr:
                return child_net

        return copy.copy(parent)

    # Function that instantiate a random block
    def generate_random_block(self):

        int_is_pool = bool(random.getrandbits(1))
        int_pool_size = random.randint(1, 8)
        int_pool_stride = random.randint(1, 2)
        int_stride = random.randint(1, 2)

        return Library_Block.Block(n_filters=random.randint(1, 30), kernel_size=(1, random.randint(1, 9)),
                                   activation=random.choice(["relu", "relu6", "silu", "hard_sigmoid"]),
                                   is_pool=int_is_pool, stride=(1, int_stride),
                                   pool_size=(1, int_pool_size), pool_stride=(1, int_pool_stride),
                                   is_dropout=bool(random.getrandbits(1)), nas_saver_name=self.nas_saver_name)

    # This function removes a block from the parent architecture (only when the network has more than 1 block)
    def remove_block(self, parent_blocks):
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write(' REMOVE')
        if len(parent_blocks) > 1:
            i_del = random.randint(1, len(parent_blocks) - 1)
            parent_blocks.pop(i_del)
        else:
            with open(self.nas_saver_name + '.txt', 'a') as writer:
                writer.write(" FORBIDDEN -> CHANGED")
            i_mod = random.randint(0, len(parent_blocks) - 1)
            parent_blocks[i_mod] = self.generate_random_block()
        return parent_blocks

    # The parameters configuration of one of the blocks of the original architecture is changed
    def change_block(self, parent_blocks):
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write(' CHANGE')
        i_mod = random.randint(0, len(parent_blocks) - 1)
        parent_blocks[i_mod] = self.generate_random_block()
        return parent_blocks

    # Add one block to the parent architecture in a random position
    def add_block(self, parent_blocks):
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write(' ADD')
        i_mod = random.randint(0, len(parent_blocks))
        parent_blocks.insert(i_mod, self.generate_random_block())
        return parent_blocks

    # Perform a training procedure on each of the candidate networks
    def proxy_train_generation(self, generation):
        gen_per = []
        for i_c in range(len(generation)):
            with open(self.nas_saver_name + '.txt', 'a') as writer:
                writer.write('Proxy training Child ' + str(i_c) + ': ')
            gen_per.append(self.proxy_train(generation[i_c]))
        return gen_per

    # Each candidate network is trained on the training data. The selection is performed on validation data.
    # The testing data are never involved. The performance on this set is measured and stored for the final
    # evaluation
    def proxy_train(self, net):
        folds_res = []
        # The training procedure is performed using a 5-fold split of the data.
        # Fold index are precomputed and stored on the data folder to ensure reproducibility
        for i_fold in range(0, 5):
            fold_train, fold_val, fold_test = Library_data_loading.load_fold_indices(i_fold, dataset= self.dataset)

            train_data = Library_data_loading.DiskDatasetFromIndex_FullParams(self.data_path, fold_train, sensor_index=self.sensor_index, coeff=net.coeff, time=net.time, freq=net.freq, dataset_name=self.dataset)
            val_data = Library_data_loading.DiskDatasetFromIndex_FullParams(self.data_path, fold_val, sensor_index=self.sensor_index, coeff=net.coeff, time=net.time, freq=net.freq, dataset_name=self.dataset)
            test_data = Library_data_loading.DiskDatasetFromIndex_FullParams(self.data_path, fold_test, sensor_index=self.sensor_index, coeff=net.coeff, time=net.time, freq=net.freq, dataset_name=self.dataset)

            train_loader = Library_data_loading.DataLoader(train_data, batch_size=self.batch_size, shuffle=True)
            val_loader = Library_data_loading.DataLoader(val_data, batch_size=self.batch_size, shuffle=True)
            test_loader = Library_data_loading.DataLoader(test_data, batch_size=self.batch_size, shuffle=True)

            net.inst_torch()
            cm_v, accuracy_v, prec_v, rec_v, f1_v, cm_ts, accuracy_ts, prec_ts, rec_ts, f1_ts = net.train_routine(train_loader, val_loader, test_loader)
            folds_res.append([cm_v, accuracy_v, prec_v, rec_v, f1_v, cm_ts, accuracy_ts, prec_ts, rec_ts, f1_ts])

        cm_v, accuracy_v, prec_v, rec_v, f1_v, cm_ts, accuracy_ts, prec_ts, rec_ts, f1_ts = Library_compute_stats.avg_fold_res(folds_res, self.nas_saver_name)

        return [cm_v, accuracy_v, prec_v, rec_v, f1_v, cm_ts, accuracy_ts, prec_ts, rec_ts, f1_ts]

    # The network with the best average validation performance on accuracy, precision, recall, and F1 is selected
    def best_child_selection(self, generation, gen_per):
        nas_logger = open(self.nas_saver_name + '.txt', 'a')
        nas_logger.write('Selection Starts: ')
        best = -10000000
        best_child = None
        for i_c in range(len(generation)):
            t_best = (gen_per[i_c][1] + gen_per[i_c][2] + gen_per[i_c][3] + gen_per[i_c][4]) / 4

            nas_logger.write(" " + str(t_best))

            if t_best > best:
                best = t_best
                best_child = copy.copy(generation[i_c])
        nas_logger.write(" \n Selection ended. Best score is " + str(best) + "\n")
        nas_logger.close()
        best_child.dump()
        return best_child, best

    # This function checks a set of conditions on the list of blocks that ensures
    # that the describer network can be implemented in Torch.
    def correct_blocklist(self, child_blocks, coeff, time, freq):
        check_data = Library_data_loading.DiskDatasetOneDatum(data_dir=self.data_path, sensor_index=self.sensor_index, coeff=coeff, time=time, freq=freq, dataset_name=self.dataset)
        check_loader = Library_data_loading.DataLoader(check_data, batch_size=1, shuffle=True)

        X_s, Y_s = next(iter(check_loader))
        input_channels = tuple(X_s.size())[1]
        input_length = tuple(X_s.size())[3]

        my_list = list(child_blocks[0].kernel_size)
        my_list[0] = tuple(X_s.size())[2]
        child_blocks[0].kernel_size = tuple(my_list)

        for i in range(len(child_blocks)):
            child_blocks[i].input_length = input_length
            child_blocks[i].input_channels = input_channels

            if i > 0:
                my_list = list(child_blocks[i].kernel_size)
                my_list[0] = 1
                child_blocks[i].kernel_size = tuple(my_list)
                if child_blocks[i].kernel_size[1] >= input_length:
                    child_blocks[i].kernel_size = (1, random.randint(1, input_length-1))

            if child_blocks[i].input_length < 20:
                child_blocks[i].is_pool = False
                child_blocks[i].stride = 1

            with open(self.nas_saver_name + '.txt', 'a') as writer:
                writer.write(' // ' + str(tuple(X_s.size())))

            X_s = child_blocks[i].forward(X_s)
            input_channels = tuple(X_s.size())[1]
            input_length = tuple(X_s.size())[3]

        return child_blocks

    # Onnx check points are generated by this function
    def save_partial(self, best_network, i_gen):

        one_datum = Library_data_loading.DiskDatasetOneDatum(self.data_path, self.sensor_index,
                                                             best_network.coeff, best_network.time, best_network.freq, dataset_name=self.dataset)
        dummy_loader = Library_data_loading.DataLoader(one_datum, batch_size=1, shuffle=True)
        dummy_input = next(iter(dummy_loader))[0].to(best_network.device)

        torch.onnx.export(
            best_network.model,
            dummy_input,
            "model_"+str(i_gen)+".onnx",
            export_params=True,
            opset_version=11,
            dynamo=False,
            do_constant_folding=True,
            input_names=['input'],
            output_names=['output'],
            dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}}
        )

        with open('Sampling_params_net_' + str(i_gen) + '.txt', 'w') as writer:
            writer.write("coeff = "+str(best_network.coeff)+"\n" +
                         "time = " + str(best_network.time)+"\n" +
                         "freq = " + str(best_network.freq))
